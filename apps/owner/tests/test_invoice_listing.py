from apps.billing.models import Invoice
from apps.orders.models import Order
from apps.tenancy.context import tenant_context
from .test_order_groups import grouped
from .test_owner import kitchens,owner,signed_in,HOST


def test_order_lists_show_primary_invoice_numbers_in_sequence_and_unissued_last(signed_in,kitchens,grouped):
    with tenant_context(kitchens[0]):
        older=grouped['single-breakfast'];newer=grouped['single-lunch']
        for seq,order in [(2,older),(1,newer)]:
            Invoice.objects.create(kind='bill',series='bill',number=f'AF/26-27/{seq:05}',financial_year='26-27',sequence_no=seq,order=order,total=110,amount_words='One hundred ten')
        Invoice.objects.create(kind='credit_note',series='credit',number='CN/26-27/00001',financial_year='26-27',sequence_no=1,order=older,total=1,amount_words='One')
    r=signed_in.get('/manage/orders/',{'sort':'invoice'},HTTP_HOST=HOST)
    assert r.status_code==200
    assert [o.pk for o in r.context['page']][:2]==[newer.pk,older.pk]
    assert b'AF/26-27/00001' in r.content and b'Not issued' in r.content and b'CN/26-27' not in r.content
    assert 'sort=invoice' in r.context['meal_tabs'][0]['url']
    r=signed_in.get('/manage/orders/',{'sort':'-invoice','q':'AF/26-27'},HTTP_HOST=HOST)
    assert [o.pk for o in r.context['page']]==[older.pk,newer.pk]
    r=signed_in.get('/billing/web/',{'sort':'invoice'},HTTP_HOST=HOST)
    assert r.status_code==200 and [o.pk for o in r.context['page']][:2]==[newer.pk,older.pk]


def test_existing_orders_display_invoice_linked_numbers_and_search_both_references(signed_in,kitchens,grouped):
    from apps.orders.references import assign_invoice_reference
    from apps.billing.presentation import receipt_details
    with tenant_context(kitchens[0]):
        order=grouped['single-breakfast'];original=order.order_no
        invoice=Invoice.objects.create(kind='bill',series='bill',number='AF/26-27/00053',financial_year='26-27',sequence_no=53,order=order,total=110,amount_words='One hundred ten')
        linked=assign_invoice_reference(order,'26-27',53)
    for path in ['/manage/orders/','/billing/web/']:
        for query in [linked,original]:
            response=signed_in.get(path,{'q':query},HTTP_HOST=HOST)
            assert response.status_code==200 and [o.pk for o in response.context['page']]==[order.pk]
            assert linked.encode() in response.content
    page=signed_in.get(f'/manage/orders/{order.pk}/',HTTP_HOST=HOST)
    assert linked.encode() in page.content
    with tenant_context(kitchens[0]): assert receipt_details(invoice)['order_reference']==linked
