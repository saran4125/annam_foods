from django.utils import timezone
"""Category-only orders are enforced by cart, staff and final pricing."""
from decimal import Decimal
import pytest
from apps.tenancy.context import tenant_context
from apps.tenancy.models import TenantConfig
from apps.catalog.models import MenuCategory,MenuItem
from apps.catalog.ordering import validate_category_order,category_order_groups
from apps.orders.services import OrderError,RequestedLine,price_courier_lines,price_combined_lines
from apps.orders.models import Order,Customer
from apps.billing.services import create_staff_order,staff_catalog
from apps.storefront.tests.test_storefront import kitchen,menu,HOST,_add


@pytest.fixture
def shelves(kitchen,menu):
    with tenant_context(kitchen):
        special=MenuCategory.objects.create(name='Festival Specials',slug='festival',order_separately=True)
        normal=MenuCategory.objects.create(name='Regular pantry',slug='regular')
        inside=MenuItem.objects.create(name='Festival mix',price=50,fulfilment='courier',category=special)
        second=MenuItem.objects.create(name='Festival sweet',price=60,fulfilment='courier',category=special)
        outside=MenuItem.objects.create(name='Regular podi',price=70,fulfilment='courier',category=normal)
        MenuItem.objects.filter(pk=menu['item'].pk).update(category=special)
        TenantConfig.objects.filter(pk=kitchen.config.pk).update(features={'snacks_courier':True,'website_ordering':True},checkout_settings={'courier_enabled':True,'courier_fee':'0','courier_minimum':'0'})
    kitchen._state.fields_cache.pop('config', None)
    return special,normal,inside,second,outside


def test_category_products_mix_together_but_not_outside_and_switch_off_restores_normal(kitchen,menu,shelves):
    special,normal,a,b,outside=shelves
    with tenant_context(kitchen):
        assert price_courier_lines([RequestedLine(a.pk,1),RequestedLine(b.pk,1)])[1]==110
        assert price_combined_lines([RequestedLine(menu['item'].pk,1,'lunch'),RequestedLine(a.pk,1,'snacks')],delivery_date=menu['date'])[1]==170
        for ids in ([a.pk,outside.pk],[outside.pk,a.pk]):
            with pytest.raises(OrderError,match='Festival Specials.*must be ordered separately'):
                price_courier_lines([RequestedLine(pk,1) for pk in ids])
        assert Order.objects.count()==0
        special.order_separately=False;special.save(update_fields=['order_separately'])
        assert price_courier_lines([RequestedLine(a.pk,1),RequestedLine(outside.pk,1)])[1]==120
        assert MenuCategory.objects.get(pk=normal.pk).order_separately is False


@pytest.mark.parametrize('special_first',[True,False])
def test_cart_rejects_mixing_in_both_directions_without_losing_existing_items(client,kitchen,menu,shelves,special_first):
    special,_,a,b,outside=shelves
    first,second=(a,outside) if special_first else (outside,a)
    client.post('/cart/add/',{'kind':'shop','item_id':first.pk,'delta':1},HTTP_HOST=HOST)
    response=client.post('/cart/add/',{'kind':'shop','item_id':second.pk,'delta':1},HTTP_HOST=HOST,follow=True)
    assert 'Festival Specials' in response.content.decode()
    assert response.context['cart'].items=={str(first.pk):1}
    # A category changed after the cart was built must be checked at checkout too.
    with tenant_context(kitchen):special.order_separately=False;special.save(update_fields=['order_separately'])
    client.post('/cart/add/',{'kind':'shop','item_id':second.pk,'delta':1},HTTP_HOST=HOST)
    page=client.get('/cart/',HTTP_HOST=HOST);assert page.context['cart'].count==2
    with tenant_context(kitchen):
        special.order_separately=True;special.save(update_fields=['order_separately'])
        from apps.storefront.checkout import checkout_quote
        with pytest.raises(OrderError,match='must be ordered separately'):
            checkout_quote(kitchen,page.context['cart'],{'country':'India','city':'Chennai','pincode':'641001'})


def test_staff_mixed_category_cannot_save_and_same_category_meal_plus_shop_can(kitchen,menu,shelves):
    special,_,a,b,outside=shelves
    with tenant_context(kitchen):
        before=(Order.objects.count(),Customer.objects.count())
        fields=dict(name='Booking test',phone='919123456789',channel='manual',payment_mode='cod',zone=None,fulfilment_method='collection',actor='test')
        with pytest.raises(ValueError,match='must be ordered separately'):
            create_staff_order(kitchen,requested=[(a.pk,1,'snacks'),(outside.pk,1,'snacks')],token='blocked-category',**fields, delivery_date=timezone.localdate())
        assert (Order.objects.count(),Customer.objects.count())==before
        saved=create_staff_order(kitchen,requested=[(menu['item'].pk,1,'lunch'),(a.pk,1,'snacks')],token='same-category',**fields, delivery_date=timezone.localdate())
        assert saved.subtotal==170 and len(saved.items)==2
        catalog={entry['id']:entry for entry in staff_catalog()}
        assert catalog[a.pk]['separate_order_groups']==[{'id':special.pk,'name':special.name}]
        assert catalog[outside.pk]['separate_order_groups']==[]


def test_subcategories_and_default_library_categories_use_their_real_contents(kitchen,menu,shelves):
    special,_,a,b,outside=shelves
    with tenant_context(kitchen):
        child=MenuCategory.objects.create(name='Child specials',slug='child',parent=special)
        a.category=child;a.save(update_fields=['category'])
        validate_category_order([a.pk,b.pk])
        assert special.pk in [g['id'] for g in category_order_groups([a.pk])[a.pk]]
        child.order_separately=True;child.save(update_fields=['order_separately'])
        with pytest.raises(OrderError,match='Child specials'):validate_category_order([a.pk,b.pk])
        special.order_separately=False;special.save(update_fields=['order_separately'])
        child.order_separately=False;child.save(update_fields=['order_separately'])
        shop=MenuCategory.objects.create(name='Shop',slug='shop',order_separately=True)
        validate_category_order([a.pk,outside.pk])
        with pytest.raises(OrderError,match='Shop'):validate_category_order([menu['item'].pk,a.pk])


def test_another_tenants_category_policy_cannot_affect_this_store(kitchen,menu,shelves):
    from apps.tenancy.models import Tenant
    with tenant_context(kitchen):
        for cat in MenuCategory.objects.all():cat.order_separately=False;cat.save(update_fields=['order_separately'])
    other=Tenant.objects.create(name='Other store',slug='other-category-policy')
    with tenant_context(other):MenuCategory.objects.create(name='Private category',slug='private',order_separately=True)
    with tenant_context(kitchen):
        validate_category_order([shelves[2].pk,shelves[4].pk])
        assert all(not groups for groups in category_order_groups([shelves[2].pk,shelves[4].pk]).values())
