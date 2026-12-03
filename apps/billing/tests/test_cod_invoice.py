from decimal import Decimal
import pytest
from apps.tenancy.context import tenant_context
from apps.tenancy.models import BillingProfile
from apps.orders.models import Order, OrderEvent
from apps.billing.models import Invoice, InvoiceSequence
from apps.billing.services import issue_bill, issue_cod_invoice
from .test_portal import kitchens,owner,signed_in,item,booking,_billing_data,HOST,OTHER
from .test_services import billing_order


def test_one_cod_button_generates_invoice_and_then_shows_download_without_marking_paid(signed_in,kitchens,item):
    signed_in.post('/billing/settings/',_billing_data(),HTTP_HOST=HOST)
    signed_in.post('/billing/new/',booking(kitchens[0],item),HTTP_HOST=HOST)
    with tenant_context(kitchens[0]):order=Order.objects.get()
    path=f'/billing/orders/{order.pk}/'
    page=signed_in.get(path,HTTP_HOST=HOST)
    assert b'value="generate_cod_invoice"' in page.content
    assert b'Issue bill ' not in page.content
    assert b'value="collect_on_delivery"' not in page.content
    for _ in range(2):
        response=signed_in.post(path+'bill/',{'action':'generate_cod_invoice'},HTTP_HOST=HOST)
        assert response.status_code==302 and response['Location']==path
    with tenant_context(kitchens[0]):
        order.refresh_from_db();invoice=Invoice.objects.get(order=order)
        assert order.payment_status=='cod_pending' and order.payment_mode=='cod'
        assert invoice.payment_mode=='cod' and invoice.buyer['payment_status_at_issue']=='unpaid'
        assert OrderEvent.objects.filter(order=order,note__startswith='Payment not received.').count()==1
        number=invoice.number
    page=signed_in.get(path,HTTP_HOST=HOST)
    assert b'Download invoice PDF' in page.content and b'value="generate_cod_invoice"' not in page.content
    assert signed_in.get(f'/billing/bills/{invoice.pk}/?download=1',HTTP_HOST=HOST).content.startswith(b'%PDF')
    signed_in.post(path+'payment/',{'confirmed':'yes','reference':'collected'},HTTP_HOST=HOST)
    with tenant_context(kitchens[0]):
        order.refresh_from_db();invoice.refresh_from_db()
        assert order.payment_status=='paid' and Invoice.objects.filter(order=order).count()==1 and invoice.number==number


@pytest.mark.django_db
def test_legacy_decimal_total_is_preserved_when_today_rounding_differs(billing_order):
    tenant,order=billing_order
    order.items=[{'name':'Cow Ghee - 500gm','quantity':1,'unit_price':'360.00','line_total':'360.00'},
                 {'name':'Pottu Kadalai Urundai','quantity':1,'unit_price':'99.98','line_total':'99.98'},
                 {'name':'Pasiparuppu Laddu (5)','quantity':1,'unit_price':'90.00','line_total':'90.00'}]
    order.subtotal=Decimal('549.98');order.delivery_fee=40;order.total=Decimal('589.98');order.pricing={};order.payment_mode='manual';order.payment_status='pending';order.save()
    with tenant_context(tenant):
        BillingProfile.objects.filter(tenant=tenant).update(gst_mode='unregistered',round_total=True)
        invoice=issue_cod_invoice(order,actor='test')
        assert invoice.total==Decimal('589.98') and invoice.round_off==0
        assert sum(Decimal(line['taxable'])+Decimal(line['tax']) for line in invoice.lines)==invoice.total
        assert issue_cod_invoice(order,actor='test').pk==invoice.pk
        # A frozen explicit rounding policy is still enforced for newer orders.
        second=Order.objects.get(pk=order.pk);second.pk=None;second.invoice_order_no='';second.order_no='EXPLICIT-ROUNDING';second.pricing={'round_total':True};second.save()
        with pytest.raises(ValueError,match='does not match'):issue_bill(second,allow_unpaid=True)


@pytest.mark.django_db
def test_failed_cod_issue_rolls_back_payment_choice_events_and_invoice_number(billing_order):
    tenant,order=billing_order
    order.payment_status='pending';order.payment_mode='manual';order.total=999;order.save()
    with tenant_context(tenant):
        before=OrderEvent.objects.filter(order=order).count()
        with pytest.raises(ValueError,match='does not match'):issue_cod_invoice(order,actor='test')
        order.refresh_from_db()
        assert order.payment_mode=='manual' and order.payment_status=='pending'
        assert not Invoice.objects.exists() and not InvoiceSequence.objects.exists()
        assert OrderEvent.objects.filter(order=order).count()==before


@pytest.mark.django_db
@pytest.mark.parametrize('mode,status,order_status',[('online','pending','placed'),('manual','paid','placed'),('manual','refunded','placed'),('cod','cod_pending','cancelled')])
def test_cod_invoice_cannot_change_online_paid_refunded_or_cancelled_orders(billing_order,mode,status,order_status):
    tenant,order=billing_order
    order.payment_mode=mode;order.payment_status=status;order.status=order_status;order.save()
    with tenant_context(tenant):
        with pytest.raises(ValueError):issue_cod_invoice(order,actor='test')
        assert not Invoice.objects.exists()
