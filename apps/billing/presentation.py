"""Receipt display values derived only from the issued invoice snapshots."""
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
    # New bills keep the logo at issuance. Older bills use their store's current
    # logo without rewriting any issued financial or legal information.
    image = seller.get('logo_url')
    if 'logo_url' not in seller:
        theme = invoice.tenant.config.theme or {}
        image = theme.get('billing_logo_url') or theme.get('logo_url', '')
    address = buyer.get('delivery_address') or {}
    address_lines = []
    for key in ('line1', 'line2', 'address', 'street', 'area', 'landmark'):
        value = str(address.get(key) or '').strip()
        if value and value.casefold() not in {line.casefold() for line in address_lines}:
            address_lines.append(value)
    locality = ', '.join(str(address.get(key) or '').strip() for key in ('city', 'state', 'pincode')
                         if str(address.get(key) or '').strip())
    if locality:
        address_lines.append(locality)
    lines = []
    discount = Decimal('0')
    for line in invoice.lines:
        entry = dict(line)
        entry['amount'] = Decimal(str(line['taxable'])) + Decimal(str(line['tax']))
        entry['discount_amount'] = Decimal(str(line.get('discount', '0')))
        discount += entry['discount_amount']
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
    settlement=invoice_payment(invoice)
    header_cod=invoice.payment_mode == PaymentMode.COD and not settlement['payment_received'] and not settlement['payment_refunded'] and invoice.kind != 'credit_note'
    return {**settlement, 'header_cod':header_cod, 'logo_url': logo_url(image), 'tagline': tagline, 'delivery_date': delivery_date,
            'address_lines': address_lines, 'document_title':document_title, 'product_lines':product_lines,
            'items_subtotal':items_subtotal, 'delivery_amount':delivery_amount, 'delivery_line':delivery_line, 'bank_rows':bank_rows,
            'collection': address.get('fulfilment') == 'Collection',
            'cash_on_delivery': invoice.payment_mode == PaymentMode.COD,
            'lines': lines, 'discount': discount, 'payment_label': payment,
            'is_credit': invoice.kind == 'credit_note',
            'tax_registered': seller.get('gst_mode') == 'regular'}
