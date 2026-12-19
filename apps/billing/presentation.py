"""Shared document layout values from issued invoices or frozen order summaries."""
import re
from datetime import date
from decimal import Decimal
from urllib.parse import urlsplit

from apps.orders.models import PaymentMode


def logo_url(value):
    if not isinstance(value, str):
        return ''
    value = value.strip()
    from apps.content.storage import LEGACY_BILL_LOGO, BILL_LOGO
    if value == LEGACY_BILL_LOGO:
        value = BILL_LOGO
    if value.startswith('media/'):
        value = '/' + value
    if not value or '\\' in value or any(ord(char) < 32 for char in value):
        return ''
    try:
        parsed = urlsplit(value)
    except ValueError:
        return ''
    if value.startswith('/') and not value.startswith('//') and not parsed.netloc:
        return value
    if parsed.scheme in ('https', 'http') and parsed.netloc and not parsed.username and not parsed.password:
        return value
    return ''


def invoice_payment(invoice):
    """Settlement is current metadata; the issued amounts and buyer stay frozen."""
    issued_unpaid = invoice.kind != 'credit_note' and invoice.buyer.get('payment_status_at_issue') == 'unpaid'
    status = 'paid'
    reference = invoice.payment_ref
    credits = Decimal('0')
    if issued_unpaid:
        from apps.orders.models import Order
        from apps.tenancy.context import tenant_context
        from .models import Invoice
        with tenant_context(invoice.tenant):
            order = Order.objects.filter(pk=invoice.order_id).first() if invoice.order_id else None
            status = order.payment_status if order else 'pending'
            reference = order.payment_reference if order and status == 'paid' else ''
            credits = sum((v for v in Invoice.objects.filter(original=invoice, kind='credit_note').values_list('total',flat=True)), Decimal('0'))
    paid = status == 'paid'
    refunded = status == 'refunded'
    due = max(invoice.total - credits, Decimal('0')) if not paid and not refunded else Decimal('0')
    return {'issued_unpaid':issued_unpaid, 'payment_received':paid, 'payment_refunded':refunded,
            'amount_due':due, 'settlement_reference':reference}


def receipt_details(invoice):
    seller, buyer = invoice.seller, invoice.buyer
    order_reference = getattr(invoice, 'order_reference', None) or buyer.get('order_no', '')
    # New bills keep the logo at issuance. Older bills use their store's current
    # logo without rewriting any issued financial or legal information.
    image = seller.get('logo_url')
    if 'logo_url' not in seller:
        theme = invoice.tenant.config.theme or {}
        image = theme.get('billing_logo_url') or theme.get('logo_url', '')
    address = buyer.get('delivery_address') or {}
    address_lines = []
    for key in ('line1', 'line2', 'address', 'street', 'landmark'):
        for line in str(address.get(key) or '').splitlines():
            value = line.strip()
            if value and ' '.join(value.split()).casefold() not in {' '.join(old.split()).casefold() for old in address_lines}:
                address_lines.append(value)
    pincode = str(address.get('pincode') or '').strip()
    if pincode and not re.search(r'(?<!\w)' + re.escape(pincode) + r'(?!\w)', ' '.join(address_lines), re.IGNORECASE):
        address_lines.append(pincode)
    billing_address = str(buyer.get('billing_address') or '').strip()
    billing_address_lines = [line.strip() for line in billing_address.splitlines() if line.strip()] if billing_address else list(address_lines)
    lines = []
    discount = Decimal('0')
    from .documents import MEAL_LABELS, line_meal_key
    source_lines = []
    if getattr(invoice, 'order_id', None) and any('meal_key' not in line for line in invoice.lines):
        source_lines = invoice.order.items
    for index, line in enumerate(invoice.lines):
        entry = dict(line)
        source = source_lines[index] if index < len(source_lines) and source_lines[index].get('name') == line.get('description') else {}
        entry['meal_label'] = MEAL_LABELS.get(line_meal_key(line, line_meal_key(source)), '')
        entry['amount'] = Decimal(str(line['taxable'])) + Decimal(str(line['tax']))
        entry['discount_amount'] = Decimal(str(line.get('discount', '0')))
        discount += entry['discount_amount']
        if buyer.get('order_discount'):
            entry['discount_amount'] = Decimal('0')
        lines.append(entry)
    try:
        payment = {PaymentMode.ONLINE: 'Online payment', PaymentMode.MANUAL: 'Manual payment',
                   PaymentMode.COD: 'Cash on delivery'}[PaymentMode(invoice.payment_mode)]
    except ValueError:
        payment = invoice.payment_mode
    try:
        delivery_date = date.fromisoformat(str(buyer.get('delivery_date') or ''))
    except ValueError:
        delivery_date = None
    tagline = seller.get('tagline', invoice.tenant.config.tagline)
    # Delivery is a frozen invoice line, moved visually to the totals block.
    product_lines = list(lines)
    delivery_line = None
    if invoice.kind != 'credit_note' and product_lines and product_lines[-1]['description'] == 'Delivery fee':
        delivery_line = product_lines.pop()
    registered = seller.get('gst_mode') == 'regular'
    base_key = 'taxable' if registered else 'amount'
    items_subtotal = sum((Decimal(str(line[base_key])) for line in product_lines), Decimal('0'))
    delivery_amount = Decimal(str(delivery_line[base_key])) if delivery_line else Decimal('0')
    bank = seller.get('bank_details') if isinstance(seller.get('bank_details'),dict) else {}
    bank_rows = [(label, bank.get(key) or seller.get(key)) for key,label in
        [('bank_name','Bank'),('account_holder','Account holder'),('account_number','Account number'),('ifsc','IFSC code'),('swift_code','SWIFT code')]
        if bank.get(key) or seller.get(key)]
    document_title = {'bill':'INVOICE','tax_invoice':'TAX INVOICE','bill_of_supply':'BILL OF SUPPLY','credit_note':'CREDIT NOTE'}.get(invoice.kind,'INVOICE')
    is_summary=invoice.kind == 'order_summary'
    settlement=invoice.summary_payment if is_summary else invoice_payment(invoice)
    header_cod=invoice.payment_mode == PaymentMode.COD and not settlement['payment_received'] and not settlement['payment_refunded'] and invoice.kind != 'credit_note'
    return {**settlement, 'order_reference':order_reference, 'header_cod':header_cod, 'logo_url': logo_url(image), 'tagline': tagline, 'delivery_date': delivery_date,
            'address_lines': address_lines, 'billing_address_lines':billing_address_lines, 'document_title':'ORDER SUMMARY' if is_summary else document_title, 'product_lines':product_lines,
            'is_summary':is_summary, 'summary_adjustment':getattr(invoice,'summary_adjustment',Decimal('0')),
            'summary_payment_label':getattr(invoice,'summary_payment_label',''),
            'items_subtotal':invoice.items_subtotal if is_summary else items_subtotal, 'delivery_amount':delivery_amount, 'delivery_line':delivery_line, 'bank_rows':bank_rows,
            'collection': address.get('fulfilment') == 'Collection',
            'cash_on_delivery': invoice.payment_mode == PaymentMode.COD,
            'lines': lines, 'discount': discount, 'payment_label': payment,
            'is_credit': invoice.kind == 'credit_note',
            'tax_registered': seller.get('gst_mode') == 'regular'}


def order_summary_document(order):
    """Read-only layout adapter: no invoice row, number allocation, tax repricing or save."""
    from types import SimpleNamespace
    from apps.tenancy.context import tenant_context
    from apps.tenancy.models import BillingProfile
    from .services import _amount_words
    with tenant_context(order.tenant):
        profile=BillingProfile.objects.get(tenant=order.tenant)
    from apps.content.storage import BILL_LOGO
    theme=order.tenant.config.theme or {}
    seller={key:getattr(profile,key,'') for key in ('address','state','state_code','gstin','fssai_no','footer')}
    seller.update(name=profile.legal_name or order.tenant.name,gst_mode='unregistered',
                  tagline=order.tenant.config.tagline,logo_url=theme.get('billing_logo_url') or theme.get('logo_url') or BILL_LOGO)
    buyer={'name':order.address.get('recipient_name') or order.customer.name,
           'phone':order.address.get('phone') or order.customer.phone,'delivery_address':order.address,
           'order_no':order.display_order_no,'slot':order.meal_label,
           'delivery_date':order.delivery_date.isoformat() if order.delivery_date else '',
           **{key:order.buyer_gst.get(key,'') for key in ('business_name','billing_address','gstin')}}
    lines=[{'description':line['name'],'quantity':line['quantity'],'unit_price':line['unit_price'],
            'taxable':line['line_total'],'tax':'0','discount':line.get('discount_amount','0'),'sac':line.get('sac',''),'meal_key':line.get('meal_key',line.get('meal_label',''))} for line in order.items]
    lines.append({'description':'Delivery fee','quantity':1,'unit_price':str(order.delivery_fee),
                  'taxable':str(order.delivery_fee),'tax':'0','discount':'0','sac':''})
    paid=order.payment_status=='paid';refunded=order.payment_status=='refunded'
    return SimpleNamespace(kind='order_summary',number=order.display_order_no,issued_at=order.placed_at,
        tenant=order.tenant,buyer=buyer,seller=seller,lines=lines,total=order.total,items_subtotal=order.subtotal,
        round_off=Decimal('0'),payment_mode=order.payment_mode,amount_words=_amount_words(order.total),
        summary_adjustment=order.total-order.subtotal-order.delivery_fee,
        summary_payment_label='Payment status: '+order.get_payment_status_display(),
        summary_payment={'issued_unpaid':True,'payment_received':paid,'payment_refunded':refunded,
                         'amount_due':Decimal('0') if paid or refunded else order.total,'settlement_reference':''},
        get_kind_display=lambda:'Order summary')
