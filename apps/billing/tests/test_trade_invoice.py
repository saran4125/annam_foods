from copy import deepcopy
from decimal import Decimal
from io import BytesIO
import pytest
from pypdf import PdfReader
from django.template.loader import render_to_string
from apps.tenancy.context import tenant_context
from apps.tenancy.models import BillingProfile
from apps.billing.services import issue_bill
from apps.billing.presentation import receipt_details
from apps.billing.pdf import invoice_pdf
from .test_services import billing_order


@pytest.mark.django_db
def test_three_product_cod_download_is_one_a4_page_with_logo_columns_and_matching_total(billing_order):
    tenant,order=billing_order
    order.items=[{'name':name,'quantity':1,'unit_price':amount,'line_total':amount} for name,amount in [('Cow Ghee - 500gm','360.00'),('Pottu Kadalai Urundai','99.98'),('Pasiparuppu Laddu (5)','90.00')]]
    order.subtotal=Decimal('549.98');order.delivery_fee=40;order.total=Decimal('589.98');order.payment_mode='cod';order.payment_status='cod_pending'
    order.address={'recipient_name':'Sample Customer','phone':'919000000000','line1':'H109/G1, Waves Apartments, 3rd Seaward Road, Valmiki Nagar','city':'Thiruvanmiyur','state':'Tamil Nadu','pincode':'600041'};order.save()
    with tenant_context(tenant):
        config=tenant.config;config.theme={'billing_logo_url':'/media/brand/annam-bill-logo.png'};config.save()
        BillingProfile.objects.filter(tenant=tenant).update(gst_mode='unregistered')
        invoice=issue_bill(order,allow_unpaid=True);before=deepcopy((invoice.seller,invoice.buyer,invoice.lines,invoice.total))
        details=receipt_details(invoice);html=render_to_string('billing/_invoice_body.html',{'invoice':invoice});reader=PdfReader(BytesIO(invoice_pdf(invoice)))
        assert len(reader.pages)==1
        page=reader.pages[0];text=page.extract_text()
        for value in ('INVOICE','Quantity','Unit price','549.98','40.00','589.98','Cash on delivery','Amount due'):assert value in text
        assert 'no signature is required' not in text and 'af-receipt-footer' not in html
        assert text.count('Cash on delivery')==1 and 'payment pending' not in text
        assert html.count('Cash on delivery')==1 and 'af-header-badge' in html and 'payment pending' not in html
        assert page.images and abs(float(page.mediabox.width)-595.28)<1
        assert len(details['product_lines'])==3 and details['items_subtotal']==Decimal('549.98') and details['delivery_amount']==40
        assert '<th scope="col">Quantity</th>' in html and 'Same as shipping address' not in html
        assert details['billing_address_lines']==details['address_lines']
        assert 'CGST' not in html and 'GSTIN:' not in html and 'Original price' not in html
        invoice.refresh_from_db();order.refresh_from_db()
        assert (invoice.seller,invoice.buyer,invoice.lines,invoice.total)==before and order.payment_status=='cod_pending'


@pytest.mark.django_db
def test_long_invoice_repeats_product_headings_and_keeps_due_with_total(billing_order):
    tenant,order=billing_order
    order.items=[{'name':f'Product {i:02} with a longer descriptive name','quantity':1,'unit_price':'100.00','line_total':'100.00'} for i in range(60)]
    order.subtotal=6000;order.delivery_fee=0;order.total=6000;order.payment_mode='cod';order.payment_status='cod_pending';order.save()
    with tenant_context(tenant):
        BillingProfile.objects.filter(tenant=tenant).update(gst_mode='unregistered')
        invoice=issue_bill(order,allow_unpaid=True);pages=PdfReader(BytesIO(invoice_pdf(invoice))).pages
        assert len(pages)>1
        assert all('Quantity' in page.extract_text() for page in pages[:-1])
        assert 'Total payable' in pages[-1].extract_text() and 'Amount due' in pages[-1].extract_text()
        assert '6,000' in pages[-1].extract_text() or '6000.00' in pages[-1].extract_text()


@pytest.mark.django_db
def test_unissued_summary_uses_invoice_layout_with_frozen_totals_and_no_number_allocation(billing_order):
    from apps.billing.models import Invoice, InvoiceSequence
    from apps.billing.pdf import order_summary_pdf
    from apps.billing.presentation import order_summary_document
    tenant,order=billing_order
    order.items=[{'name':name,'quantity':1,'unit_price':amount,'line_total':amount} for name,amount in [('Cow Ghee - 500gm','360.00'),('Pottu Kadalai Urundai','99.98'),('Pasiparuppu Laddu (5)','90.00')]]
    order.subtotal=Decimal('549.98');order.delivery_fee=40;order.total=Decimal('584.98');order.payment_mode='cod';order.payment_status='cod_pending';order.save()
    with tenant_context(tenant):
        before=(Invoice.objects.count(),InvoiceSequence.objects.count(),order.items,order.total)
        doc=order_summary_document(order);details=receipt_details(doc)
        pages=PdfReader(BytesIO(order_summary_pdf(order))).pages;text=' '.join(' '.join(p.extract_text() for p in pages).split())
        assert len(pages)==1 and all(value in text for value in ('ORDER SUMMARY','Quantity','Unit price','Shipping address','584.98','-5.00','not a tax invoice'))
        assert text.count('Cash on delivery')==1 and 'Invoice No:' not in text and 'Authorised signatory' not in text
        assert details['summary_adjustment']==-5 and details['items_subtotal']==Decimal('549.98')
        order.refresh_from_db()
        assert (Invoice.objects.count(),InvoiceSequence.objects.count(),order.items,order.total)==before


@pytest.mark.django_db
@pytest.mark.parametrize('separate',['','9 Billing Avenue\nThird floor\nChennai 600010'])
def test_invoice_shows_only_shipping_address_and_preserves_issued_values(billing_order,separate):
    tenant,order=billing_order
    order.address={'line1':'12 Shipping Lane','line2':'Second floor','area':'Sample area','city':'Chennai','state':'Tamil Nadu','pincode':'600004','country':'India'}
    order.buyer_gst={'billing_address':separate};order.save()
    with tenant_context(tenant):
        invoice=issue_bill(order);before=deepcopy((invoice.seller,invoice.buyer,invoice.lines,invoice.total))
        details=receipt_details(invoice);html=render_to_string('billing/_invoice_body.html',{'invoice':invoice})
        text=' '.join(' '.join(p.extract_text() for p in PdfReader(BytesIO(invoice_pdf(invoice))).pages).split())
        assert 'Same as shipping address' not in html and 'Same as shipping address' not in text
        if separate:
            assert details['billing_address_lines']==separate.splitlines()
            assert '9 Billing Avenue' not in html and '9 Billing Avenue' not in text
        else:
            assert details['billing_address_lines']==details['address_lines']
        assert html.count('12 Shipping Lane')==1 and text.count('12 Shipping Lane')==1
        assert 'Billing address' not in html and 'Billing address' not in text
        invoice.refresh_from_db();assert (invoice.seller,invoice.buyer,invoice.lines,invoice.total)==before


@pytest.mark.django_db
def test_meal_labels_are_frozen_per_invoice_line_and_shop_has_no_label(billing_order):
    tenant,order=billing_order
    order.items=[{'name':'Idly','quantity':1,'unit_price':'100.00','line_total':'100.00','meal_key':key} for key in ('breakfast','dinner','snacks')]
    order.subtotal=300;order.delivery_fee=0;order.total=300;order.save()
    with tenant_context(tenant):
        invoice=issue_bill(order);before=deepcopy(invoice.lines)
        assert [line['meal_key'] for line in invoice.lines]==['breakfast','dinner','snacks']
        details=receipt_details(invoice)
        assert [line['meal_label'] for line in details['product_lines']]==['Breakfast','Dinner','']
        html=render_to_string('billing/_invoice_body.html',{'invoice':invoice})
        text=' '.join(p.extract_text() for p in PdfReader(BytesIO(invoice_pdf(invoice))).pages)
        assert html.count('af-item-meal')==2 and 'Breakfast' in text and 'Dinner' in text
        assert 'SAC / HSN' not in html and 'SAC / HSN' not in text
        order.items=[{**line,'meal_key':'lunch'} for line in order.items];order.save()
        assert [line['meal_label'] for line in receipt_details(invoice)['product_lines']]==['Breakfast','Dinner','']
        invoice.refresh_from_db();assert invoice.lines==before
        # Older invoices can use the already-saved order line metadata without rewriting the bill.
        invoice.lines=[{k:v for k,v in line.items() if k!='meal_key'} for line in invoice.lines]
        invoice.order=order
        assert [line['meal_label'] for line in receipt_details(invoice)['product_lines']]==['Lunch']*3


def test_document_filename_uses_safe_order_reference():
    from apps.billing.documents import document_filename
    assert document_filename('ANNAM-20261202-1234')=='Invoice_ANNAM-20261202-1234.pdf'
    assert document_filename('','Order-summary')=='Order-summary_order.pdf'
    assert '\r' not in document_filename('bad\r\nname/123') and '/' not in document_filename('bad/name')
