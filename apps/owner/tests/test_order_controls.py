"""Order controls follow the booking source and actual payment method."""
import pytest
from apps.orders.models import Order
from apps.billing.models import Invoice
from apps.tenancy.context import tenant_context
from .test_owner import kitchens, owner, signed_in, HOST
from .test_order_groups import grouped


def test_manual_billing_has_no_confirmation_or_cancellation_but_website_orders_do(signed_in, grouped):
    for key, visible in [('legacy-breakfast',False),('single-breakfast',True)]:
        response=signed_in.get(f'/manage/orders/{grouped[key].pk}/',HTTP_HOST=HOST)
        assert response.status_code==200
        assert (b'o-status-form' in response.content)==visible
        assert (b'Cancel order' in response.content)==visible
        assert b'Customer &amp; delivery' in response.content


@pytest.mark.parametrize('mode, manual_controls',[('online',False),('manual',True),('cod',True)])
def test_payment_controls_do_not_depend_on_a_razorpay_intent_existing(signed_in,kitchens,grouped,mode,manual_controls):
    order=grouped['single-breakfast']
    with tenant_context(kitchens[0]):
        Order.objects.filter(pk=order.pk).update(payment_mode=mode,payment_status='pending')
    for path in [f'/manage/orders/{order.pk}/',f'/billing/orders/{order.pk}/']:
        response=signed_in.get(path,HTTP_HOST=HOST)
        assert response.status_code==200
        assert (b'name="confirmed"' in response.content)==manual_controls
        if not manual_controls:
            assert b'Awaiting verified online payment' in response.content
            assert b'generate_cod_invoice' not in response.content


def test_issued_online_invoice_has_direct_download_without_manual_collection(signed_in,kitchens,grouped):
    order=grouped['single-breakfast']
    with tenant_context(kitchens[0]):
        Order.objects.filter(pk=order.pk).update(payment_mode='online',payment_status='paid')
        Invoice.objects.create(kind='bill',series='bill',number='AF/26-27/00001',financial_year='26-27',sequence_no=1,order=order,total=110,amount_words='One hundred ten')
    response=signed_in.get(f'/manage/orders/{order.pk}/',HTTP_HOST=HOST)
    assert b'Download invoice PDF' in response.content and b'?download=1' in response.content
    assert b'name="confirmed"' not in response.content and b'Generate bill' not in response.content


@pytest.mark.parametrize('portal',['manage','billing'])
def test_cod_collection_keeps_existing_invoice_and_only_records_payment(signed_in,kitchens,grouped,portal):
    from unittest.mock import patch
    order=grouped['legacy-breakfast']
    with tenant_context(kitchens[0]):
        Order.objects.filter(pk=order.pk).update(payment_mode='cod',payment_status='cod_pending')
        invoice=Invoice.objects.create(kind='bill',series='bill',number='AF/26-27/00001',financial_year='26-27',sequence_no=1,order=order,total=100,amount_words='One hundred',buyer={'payment_status_at_issue':'unpaid'})
        before=(invoice.number,invoice.buyer,invoice.total,invoice.issued_at)
    url=f'/{portal}/orders/{order.pk}/'
    page=signed_in.get(url,HTTP_HOST=HOST)
    assert b'Confirm payment received</button>' in page.content
    assert b'Confirm payment &amp; issue bill</button>' not in page.content
    target='apps.owner.views' if portal=='manage' else 'apps.billing.views'
    # Issued COD invoices must not call invoice generation, even after repeat clicks.
    with patch('apps.billing.services.issue_bill',side_effect=AssertionError('Invoice generation called')) if portal=='manage' else patch(target+'.issue_bill',side_effect=AssertionError('Invoice generation called')):
        for _ in range(2):
            response=signed_in.post(url+'payment/',{'confirmed':'yes','reference':'cash-collected'},HTTP_HOST=HOST)
            assert response.status_code==302 and response['Location']==url
    with tenant_context(kitchens[0]):
        order.refresh_from_db();invoice.refresh_from_db()
        assert order.payment_status=='paid' and order.payment_reference=='cash-collected'
        assert (invoice.number,invoice.buyer,invoice.total,invoice.issued_at)==before
        assert Invoice.objects.filter(order=order).count()==1
        assert order.events.filter(note__startswith='Payment receipt confirmed.').count()==1
    page=signed_in.get(url,HTTP_HOST=HOST)
    assert b'Download invoice PDF' in page.content and b'name="confirmed"' not in page.content


def test_manual_breakfast_without_slot_uses_snapshot_meal_and_shows_cod_once(signed_in, kitchens, grouped):
    order = grouped['single-breakfast']
    with tenant_context(kitchens[0]):
        Order.objects.filter(pk=order.pk).update(channel='manual', payment_mode='cod', payment_status='cod_pending')
    response = signed_in.get(f'/manage/orders/{order.pk}/', HTTP_HOST=HOST)
    assert response.status_code == 200
    assert b'Breakfast' in response.content and b'Shop order (shipped)' not in response.content
    assert response.content.count(b'Cash on delivery') == 1
