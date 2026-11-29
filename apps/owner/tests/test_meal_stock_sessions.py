from datetime import timedelta
import pytest
from django.test import Client
from django.utils import timezone
from apps.tenancy.context import tenant_context
from apps.catalog.models import MenuSchedule,InventoryBucket
from apps.catalog.inventory import set_meal_stock,configure
from apps.catalog.services import resolve_menu,published_menu
from .test_menu_groups import grouped
from .test_owner import kitchens,catalog,signed_in,owner,HOST


def test_shared_stock_toggle_changes_only_its_meal_and_date(signed_in,grouped,kitchens):
    day=timezone.localdate()+timedelta(days=1)
    with tenant_context(kitchens[0]):
        item=grouped['shared'];bf=grouped['breakfast'];dinner=grouped['dinner']
        for slot in [bf,dinner]:
            for date in [day,day+timedelta(days=1)]:MenuSchedule.objects.create(item=item,slot=slot,mode='date',on_date=date)
    url=f'/manage/dishes/{item.pk}/stock/'
    r=signed_in.post(url,{'menu_meal':'breakfast','menu_date':str(day)},HTTP_HOST=HOST);assert r.status_code==302
    with tenant_context(kitchens[0]):
        item.refresh_from_db();assert item.in_stock
        entry=lambda d,s:next(e for e in published_menu(d,s) if e.item.pk==item.pk)
        from apps.orders.models import Order
        from apps.orders.services import OrderError
        from apps.catalog.inventory import reserve
        with pytest.raises(OrderError):reserve(Order(tenant=kitchens[0],delivery_date=day,items=[{'item_id':item.pk,'meal_key':'unclassified','quantity':1,'name':item.name}]))
        assert entry(day,bf).sold_out and not entry(day,dinner).sold_out and not entry(day+timedelta(days=1),bf).sold_out
        bucket=InventoryBucket.objects.get(item=item,slot=bf,on_date=day)
        configure(item,on_date=day,slot=bf,tracked=True,quantity=3,revision=bucket.revision)
        assert entry(day,bf).sold_out
        set_meal_stock(item,on_date=day,slot=bf,in_stock=True)
        assert not entry(day,bf).sold_out
        assert InventoryBucket.objects.get(pk=bucket.pk).remaining==3
    page=signed_in.get('/manage/dishes/',{'type':'scheduled','meal':'breakfast','date':str(day)},HTTP_HOST=HOST)
    assert b'name="menu_meal"' in page.content


def test_staff_csrf_failures_use_fresh_staff_login_and_keep_customer_recovery(kitchens):
    c=Client(enforce_csrf_checks=True)
    for prefix in ['/manage/','/billing/']:
        r=c.post(prefix+'login/?next='+prefix+'orders/7/',{'username':'bad','password':'bad'},HTTP_HOST=HOST)
        assert r.status_code==303 and r.url.startswith(prefix+'login/?next=')
        r=c.get(r.url,HTTP_HOST=HOST);assert r.status_code==200 and b'csrfmiddlewaretoken' in r.content and 'no-store' in r['Cache-Control']
        r=c.post(prefix+'orders/7/',{},HTTP_HOST=HOST)
        assert r.status_code==403 and b'staff session' in r.content and b'Back to your cart' not in r.content
    r=c.post('/checkout/',{},HTTP_HOST=HOST);assert r.status_code==403 and b'That page was out of date' in r.content
