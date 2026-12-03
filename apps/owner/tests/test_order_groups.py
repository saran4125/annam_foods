"""Meal tabs classify whole saved orders, including explicit combined orders."""
from datetime import time
import pytest
from apps.owner.tests.test_owner import kitchens, owner, signed_in, HOST, OTHER
from apps.tenancy.context import tenant_context
from apps.catalog.models import Slot
from apps.orders.models import Order, Customer
from apps.owner.order_groups import meal_group


@pytest.fixture
def grouped(kitchens):
    with tenant_context(kitchens[0]):
        buyer = Customer.objects.create(name='Same customer', phone='919999999999')
        breakfast = Slot.objects.create(key='breakfast', label='Breakfast', order_cutoff=time(9))
        result = {}
        for name, keys in [('single-breakfast',['breakfast']),('single-lunch',['lunch']),
                           ('single-dinner',['dinner']),('single-snacks',['snacks']),
                           ('combined',['lunch','breakfast']),('all-three',['snacks','breakfast','lunch'])]:
            result[name] = Order.objects.create(order_no=name,customer=buyer,channel='web',
                subtotal=100,delivery_fee=10,total=110,
                items=[{'meal_key':key,'name':'Item','quantity':1} for key in keys],
                slot=breakfast if name=='combined' else None)
        result['legacy-breakfast'] = Order.objects.create(order_no='legacy-breakfast',customer=buyer,
            channel='manual',slot=breakfast,subtotal=100,total=100,items=[{'name':'Old item','quantity':1}])
        result['legacy-shop'] = Order.objects.create(order_no='legacy-shop',customer=buyer,
            channel='web',fulfilment='courier',subtotal=100,total=100,items=[{'name':'Old shop item','quantity':1}])
    with tenant_context(kitchens[1]):
        other = Customer.objects.create(name='Rival',phone='918888888888')
        Order.objects.create(order_no='PRIVATE-RIVAL-COMBO',customer=other,channel='web',subtotal=999,total=999,
            items=[{'meal_key':'breakfast'},{'meal_key':'lunch'}])
    return result


def test_combined_tab_shows_only_the_combined_order_without_merging_customer_orders(signed_in,grouped):
    response=signed_in.get('/manage/orders/',{'meal_group':'breakfast+lunch'},HTTP_HOST=HOST)
    assert response.status_code==200
    assert [o.pk for o in response.context['page']]==[grouped['combined'].pk]
    assert response.context['page'][0].staff_meal_label=='Breakfast + Lunch'
    assert response.context['page'][0].total==110
    assert b'PRIVATE-RIVAL-COMBO' not in response.content
    assert b'aria-current="page"' in response.content


@pytest.mark.parametrize('group,names',[
    ('breakfast',{'single-breakfast','legacy-breakfast'}),('lunch',{'single-lunch'}),
    ('dinner',{'single-dinner'}),('snacks',{'single-snacks','legacy-shop'}),
    ('breakfast+lunch+snacks',{'all-three'}),('all',{'single-breakfast','single-lunch','single-dinner','single-snacks','combined','all-three','legacy-breakfast','legacy-shop'}),
])
def test_meal_groups_are_exact_and_support_legacy_snapshots(signed_in,grouped,group,names):
    response=signed_in.get('/manage/orders/',{'meal_group':group},HTTP_HOST=HOST)
    assert {o.order_no for o in response.context['page']}==names


def test_search_status_counts_and_pagination_preserve_the_selected_group(signed_in,kitchens,grouped):
    with tenant_context(kitchens[0]):
        order=grouped['combined']
        Order.objects.filter(pk=order.pk).update(status='confirmed')
        for i in range(31):
            Order.objects.create(order_no=f'page-combo-{i}',customer=order.customer,channel='manual',status='confirmed',
                subtotal=100,total=100,items=[{'meal_key':'breakfast'},{'meal_key':'lunch'}])
    response=signed_in.get('/manage/orders/',{'meal_group':'breakfast+lunch','status':'confirmed','q':'page-'},HTTP_HOST=HOST)
    assert response.context['page'].paginator.count==31
    combined=next(t for t in response.context['combined_tabs'] if t['active'])
    assert combined['count']==31
    html=response.content.decode()
    assert 'meal_group=breakfast%2Blunch' in html and 'status=confirmed' in html and 'q=page-' in html
    assert 'name="meal_group" value="breakfast+lunch"' in html
    response=signed_in.get('/manage/orders/',{'meal_group':'breakfast+lunch','status':'confirmed','q':'page-','page':2},HTTP_HOST=HOST)
    assert len(response.context['page'])==1


def test_unknown_group_defaults_to_all_and_staff_scope_is_enforced(signed_in,grouped):
    response=signed_in.get('/manage/orders/',{'meal_group':'not-valid'},HTTP_HOST=HOST)
    assert response.context['meal_group']=='all' and response.context['page'].paginator.count==8
    assert signed_in.get('/manage/orders/',HTTP_HOST=OTHER).status_code==403


def test_unknown_or_invalid_legacy_combinations_stay_visible_for_review():
    assert meal_group([{'meal_key':'unclassified'}],None,'scheduled')=='other'
    assert meal_group([{'meal_key':'dinner'},{'meal_key':'lunch'}],None,'scheduled')=='other'
    assert meal_group([],None,'scheduled')=='other'


def test_tomorrow_tab_uses_delivery_date_in_india_not_order_or_invoice_date(signed_in,kitchens,grouped):
    from datetime import date, datetime, timezone as dt_timezone
    from unittest.mock import patch
    # It is already 4 December in India, although UTC still says 3 December.
    now=datetime(2026,12,3,19,0,tzinfo=dt_timezone.utc)
    tomorrow=date(2026,12,5)
    with tenant_context(kitchens[0]):
        Order.objects.filter(pk=grouped['single-dinner'].pk).update(delivery_date=tomorrow,placed_at=datetime(2026,11,20,tzinfo=dt_timezone.utc))
        Order.objects.filter(pk=grouped['single-lunch'].pk).update(delivery_date=date(2026,12,4),placed_at=now)
        Order.objects.filter(pk=grouped['combined'].pk).update(delivery_date=tomorrow)
    with tenant_context(kitchens[1]):
        Order.objects.update(delivery_date=tomorrow)
    with patch('apps.owner.order_groups.timezone.now',return_value=now):
        response=signed_in.get('/manage/orders/',{'delivery_day':'tomorrow'},HTTP_HOST=HOST)
    assert response.status_code==200
    assert {o.pk for o in response.context['page']}=={grouped['single-dinner'].pk,grouped['combined'].pk}
    assert response.context['delivery_tomorrow']==tomorrow
    tabs={tab['key']:tab for tab in response.context['delivery_tabs']}
    assert tabs['tomorrow']['active'] and tabs['tomorrow']['count']==2 and tabs['all']['count']==8
    assert 'delivery_day=tomorrow' in next(t['url'] for t in response.context['meal_tabs'] if t['key']=='dinner')
    assert b'PRIVATE-RIVAL-COMBO' not in response.content


def test_tomorrow_filter_combines_search_status_meal_and_pagination(signed_in,kitchens,grouped):
    from datetime import timedelta
    from django.utils import timezone
    from zoneinfo import ZoneInfo
    tomorrow=timezone.localdate(timezone=ZoneInfo('Asia/Kolkata'))+timedelta(days=1)
    with tenant_context(kitchens[0]):
        buyer=grouped['combined'].customer
        for i in range(31):
            Order.objects.create(order_no=f'tomorrow-page-{i}',customer=buyer,channel='manual',status='confirmed',
                delivery_date=tomorrow,subtotal=100,total=100,items=[{'meal_key':'breakfast'},{'meal_key':'lunch'}])
        Order.objects.create(order_no='tomorrow-page-other-date',customer=buyer,status='confirmed',
            delivery_date=tomorrow-timedelta(days=1),subtotal=100,total=100,items=[{'meal_key':'breakfast'},{'meal_key':'lunch'}])
    params={'delivery_day':'tomorrow','meal_group':'breakfast+lunch','status':'confirmed','q':'tomorrow-page','sort':'invoice'}
    response=signed_in.get('/manage/orders/',params,HTTP_HOST=HOST)
    assert response.context['page'].paginator.count==31
    tabs={tab['key']:tab for tab in response.context['delivery_tabs']}
    assert tabs['tomorrow']['count']==31 and tabs['all']['count']==32
    assert 'delivery_day=tomorrow' in response.context['pagination_query']
    assert 'sort=invoice' in response.context['pagination_query']
    assert b'name="delivery_day" value="tomorrow"' in response.content
    response=signed_in.get('/manage/orders/',{**params,'page':2},HTTP_HOST=HOST)
    assert len(response.context['page'])==1
    response=signed_in.get('/manage/orders/',{**params,'delivery_day':'all'},HTTP_HOST=HOST)
    assert response.context['page'].paginator.count==32


def test_invalid_delivery_day_falls_back_to_all_dates(signed_in,grouped):
    response=signed_in.get('/manage/orders/',{'delivery_day':'bad-date'},HTTP_HOST=HOST)
    assert response.status_code==200 and response.context['delivery_day']=='all'
    assert response.context['page'].paginator.count==8
