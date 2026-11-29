from datetime import timedelta
from decimal import Decimal
from django.utils import timezone
from apps.orders.models import Order,Customer
from apps.orders.reports import report_data
from apps.tenancy.context import tenant_context
from apps.storefront.tests.test_storefront import kitchen


def test_group_cards_include_unpaid_manual_orders_and_deduplicate_combined_orders(kitchen):
    with tenant_context(kitchen):
        c=Customer.objects.create(name='Report fixture',phone='9876543111')
        lines=[{'item_id':1,'name':'A','meal_key':'breakfast','quantity':1,'line_total':'15.00'},{'item_id':2,'name':'B','meal_key':'breakfast','quantity':2,'line_total':'25.00'},{'item_id':3,'name':'C','meal_key':'lunch','quantity':3,'line_total':'60.00'}]
        Order.objects.create(order_no='REPORT-FIXTURE',customer=c,channel='manual',payment_status='cod_pending',items=lines,subtotal=100,delivery_fee=20,total=120)
        now=timezone.now();r=report_data(start=now-timedelta(minutes=1),end=now+timedelta(minutes=1));g={g['key']:g for g in r['groups']}
        assert r['order_count']==1 and r['product_count']==3 and r['items_amount']==Decimal('100')
        assert g['breakfast']['orders']==1 and g['breakfast']['quantity']==3 and g['breakfast']['amount']==40
        assert g['lunch']['orders']==1 and g['breakfast']['basis_points']==4000
        assert g['dinner']['quantity']==0 and g['snacks']['amount']==0
        r=report_data(start=now-timedelta(minutes=1),end=now+timedelta(minutes=1),meal='breakfast')
        assert r['quantity']==3 and r['order_count']==1 and r['items_amount']==40


def test_empty_category_charts_are_zero_without_division_errors(kitchen):
    with tenant_context(kitchen):
        now=timezone.now();r=report_data(start=now-timedelta(minutes=1),end=now+timedelta(minutes=1))
        assert len(r['groups'])==4 and r['product_count']==0
        assert all(g['basis_points']==0 and not g['rows'] and g['orders']==0 for g in r['groups'])
