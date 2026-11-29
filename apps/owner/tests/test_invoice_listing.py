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
