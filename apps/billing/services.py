"""Invoice issuance and numbering. All numbers are consumed with the bill row."""
from decimal import Decimal, ROUND_HALF_UP

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.catalog.models import MenuItem
from apps.orders.models import Channel, Order, PaymentStatus
from apps.tenancy.context import tenant_context
from apps.tenancy.models import BillingProfile, Tenant

from .models import Invoice, InvoiceKind, InvoiceSequence, InvoiceSeries
from .pricing import allocate_order_discount, checkout_totals

CENT = Decimal("0.01")
RUPEE = Decimal("1")


def financial_year(day=None):
    day = day or timezone.localdate()
    start = day.year if day.month >= 4 else day.year - 1
    return f"{start % 100:02d}-{(start + 1) % 100:02d}"


def _amount_words(amount):
    """Return an Indian-numbering amount phrase, including paise."""
    ones = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
            "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen",
            "seventeen", "eighteen", "nineteen")
    tens = ("", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")

    def under_thousand(n):
        parts = []
        if n >= 100:
            parts.extend((ones[n // 100], "hundred"))
            n %= 100
        if n >= 20:
            parts.append(tens[n // 10])
            n %= 10
        if n:
            parts.append(ones[n])
        return " ".join(parts)

    value = int(amount.quantize(CENT, rounding=ROUND_HALF_UP) * 100)
    rupees, paise = divmod(value, 100)
    if rupees == 0:
        phrase = "zero"
    else:
        chunks = []
        crore, rupees = divmod(rupees, 10_000_000)
        lakh, rupees = divmod(rupees, 100_000)
        thousand, rupees = divmod(rupees, 1000)
        if crore: chunks.append(f"{under_thousand(crore)} crore")
        if lakh: chunks.append(f"{under_thousand(lakh)} lakh")
        if thousand: chunks.append(f"{under_thousand(thousand)} thousand")
        if rupees: chunks.append(under_thousand(rupees))
        phrase = " ".join(chunks)
    result = f"{phrase} rupees"
    if paise:
        result += f" and {under_thousand(paise)} paise"
    return result.title() + " Only"


def next_invoice_number(*, day=None):
    """Read the current year's next bill counter without reserving a number."""
    from django.db.models import Max
    fy = financial_year(day)
    saved = InvoiceSequence.objects.filter(series=InvoiceSeries.BILL, financial_year=fy).values_list('next_no', flat=True).first() or 1
    issued = Invoice.objects.filter(series=InvoiceSeries.BILL, financial_year=fy).aggregate(last=Max('sequence_no'))['last'] or 0
    return max(saved, issued + 1)


@transaction.atomic
def save_billing_settings(profile, *, next_number=None, numbering_year=None):
    """Save profile and an optional forward-only bill counter together."""
    from apps.tenancy.context import get_current_tenant
    if get_current_tenant().pk != profile.tenant_id:
        raise ValueError('Choose billing settings from this store.')
    Tenant.objects.select_for_update().get(pk=profile.tenant_id)
    if next_number is not None:
        fy = financial_year()
        if numbering_year and numbering_year != fy:
            raise ValueError('The financial year has changed. Reload billing settings before setting a number.')
        if type(next_number) is not int or not 1 <= next_number <= 2147483646:
            raise ValueError('Enter a positive whole invoice number.')
        minimum = next_invoice_number()
        if next_number < minimum:
            raise ValueError(f'The next invoice number must be at least {minimum}. Numbers cannot be reused or moved backwards.')
        number = profile.number_format.format(prefix=profile.invoice_prefix, fy=fy, seq=next_number)
        if len(number) > 16:
            raise ValueError('The invoice number would exceed 16 characters. Choose a smaller number or shorter prefix.')
        if Invoice.objects.filter(number=number).exists():
            raise ValueError('That invoice number has already been issued. Choose a higher number.')
        InvoiceSequence.objects.update_or_create(series=InvoiceSeries.BILL, financial_year=fy, defaults={'next_no': next_number})
    profile.save()
    return profile


def allocate_number(tenant, series=InvoiceSeries.BILL, *, day=None):
    """Allocate within an enclosing transaction; caller must create the invoice."""
    Tenant.objects.select_for_update().get(pk=tenant.pk)
    fy = financial_year(day)
    try:
        sequence = InvoiceSequence.objects.select_for_update().get(series=series, financial_year=fy)
    except InvoiceSequence.DoesNotExist:
        try:
            with transaction.atomic():
                sequence = InvoiceSequence.objects.create(series=series, financial_year=fy, next_no=1)
        except IntegrityError:
            sequence = InvoiceSequence.objects.select_for_update().get(series=series, financial_year=fy)
    number_value = sequence.next_no
    sequence.next_no = number_value + 1
    sequence.save(update_fields=["next_no"])
    profile = tenant.billing_profile
    prefix = profile.invoice_prefix + ("C" if series == InvoiceSeries.CREDIT else "")
    number = profile.number_format.format(prefix=prefix, fy=fy, seq=number_value)
    if len(number) > 16:
        raise ValueError("Invoice number exceeds the 16-character legal limit.")
    return fy, number_value, number


def _seller_snapshot(tenant, profile):
    from .presentation import logo_url
    return {"name": profile.legal_name or tenant.name, "address": profile.address,
            "state": profile.state, "state_code": profile.state_code,
            "gstin": profile.gstin, "fssai_no": profile.fssai_no,
            "gst_mode": profile.gst_mode, "sac": profile.sac, "footer": profile.footer,
            "logo_url": logo_url((tenant.config.theme or {}).get("billing_logo_url") or (tenant.config.theme or {}).get("logo_url", "")),
            "tagline": tenant.config.tagline}


@transaction.atomic
def issue_bill(order, *, gst_details=None, force=False, allow_unpaid=False):
    """Issue exactly one immutable bill for an eligible order."""
    order = Order.all_tenants.select_for_update().select_related("customer", "tenant").get(pk=order.pk)
    with tenant_context(order.tenant):
        existing = Invoice.objects.filter(order=order).exclude(kind=InvoiceKind.CREDIT_NOTE).first()
        if existing:
            return existing
        if hasattr(order, "online_payment") and order.online_payment.mode == "test":
            raise ValueError("Test payments do not issue real bills. Switch to live mode for production payments.")
        unpaid = order.payment_status != PaymentStatus.PAID
        if unpaid:
            if not allow_unpaid:
                raise ValueError("Payment must be confirmed before issuing a bill.")
            if (order.payment_mode not in ('manual', 'cod') or hasattr(order, 'online_payment')
                    or order.status == 'cancelled' or order.payment_status not in ('pending', 'cod_pending')):
                raise ValueError('Only an active manual-payment order can receive an unpaid bill.')
        try:
            profile = BillingProfile.objects.get(tenant=order.tenant)
        except BillingProfile.DoesNotExist as exc:
            raise ValueError("Complete billing settings before issuing a bill.") from exc
        validate_billing_profile(profile)

        # Checkout freezes tax/rounding choices with the order. Later settings
        # edits must not change what a customer already agreed to pay.
        for key, value in order.pricing.items():
            if key in ('gst_mode', 'prices_include_tax', 'round_total', 'delivery_fee_taxable'):
                setattr(profile, key, value)
            elif key == 'tax_rate':
                profile.tax_rate = Decimal(value)
        if profile.gst_mode == "regular":
            kind = InvoiceKind.TAX_INVOICE
        elif profile.gst_mode == "composition":
            kind = InvoiceKind.BILL_OF_SUPPLY
        else:
            kind = InvoiceKind.BILL

        buyer_data = {"name": order.address.get("recipient_name", order.customer.name), "phone": order.address.get("phone", order.customer.phone),
                      "delivery_address": order.address, "order_no": order.order_no,
                      "channel": order.get_channel_display(), "courier_deferred":bool(order.address.get("courier_deferred")),
                      "delivery_date": str(order.delivery_date or ""),
                      "slot": order.meal_label}
        if gst_details:
            buyer_data.update(gst_details)
        elif order.buyer_gst:
            buyer_data.update(order.buyer_gst)
        elif order.pricing and order.channel == Channel.WEB:
            # Guest checkout is B2C. An unverified phone number must never
            # import an existing customer's private GST/business identity.
            buyer_data.update({"gstin": "", "business_name": "", "billing_address": ""})
        else:
            buyer_data.update({"gstin": order.customer.gstin, "business_name": order.customer.business_name,
                               "billing_address": order.customer.billing_address})

        if order.pricing and order.discount and order.channel != Channel.WEB:
            buyer_data["order_discount"] = str(order.discount)

        source_items = {item.pk: item for item in MenuItem.objects.filter(
            pk__in=[line.get("item_id") for line in order.items if line.get("item_id")]
        )}
        snapshots = []
        taxable_total = cgst_total = sgst_total = igst_total = Decimal("0")
        for line, order_discount in zip(order.items, allocate_order_discount(order.items, order.discount)):
            quantity = int(line["quantity"])
            gross = Decimal(str(line["line_total"])).quantize(CENT) - order_discount
            discount = order_discount + Decimal(line.get("discount_amount", "0"))
            item = source_items.get(line.get("item_id"))
            rate = Decimal(line["tax_rate"]) if order.pricing and "tax_rate" in line else ((item.tax_rate if item and item.tax_rate is not None else profile.tax_rate) if kind == InvoiceKind.TAX_INVOICE else Decimal("0"))
            price_base = gross / (Decimal("1") + rate / 100) if profile.prices_include_tax and rate else gross
            taxable = price_base.quantize(CENT, rounding=ROUND_HALF_UP)
            tax = (gross - taxable if profile.prices_include_tax else (taxable * rate / 100).quantize(CENT, rounding=ROUND_HALF_UP))
            place_code = str(order.address.get("state_code", ""))
            interstate = bool(place_code and profile.state_code and place_code != profile.state_code)
            cgst = Decimal("0") if interstate else (tax / 2).quantize(CENT, rounding=ROUND_HALF_UP)
            sgst = Decimal("0") if interstate else tax - cgst
            igst = tax if interstate else Decimal("0")
            from .documents import line_meal_key
            meal = line_meal_key(line, "snacks" if item and item.fulfilment == "courier" else (order.slot.key if order.slot_id else ""))
            snapshots.append({"meal_key": meal, "description": line["name"], "sac": line.get("sac") or (item.sac if item and item.sac else profile.sac),
                              "quantity": quantity, "unit_price": line["unit_price"],
                              "discount": str(discount), "taxable": str(taxable), "tax_rate": str(rate), "tax": str(tax),
                              "cgst": str(cgst), "sgst": str(sgst), "igst": str(igst)})
            taxable_total += taxable
            cgst_total += cgst
            sgst_total += sgst
            igst_total += igst

        if order.delivery_fee:
            fee = Decimal(order.delivery_fee).quantize(CENT)
            rate = profile.tax_rate if profile.delivery_fee_taxable and kind == InvoiceKind.TAX_INVOICE else Decimal("0")
            base = fee / (Decimal("1") + rate / 100) if profile.prices_include_tax and rate else fee
            base = base.quantize(CENT, rounding=ROUND_HALF_UP)
            tax = fee - base if profile.prices_include_tax and rate else (base * rate / 100).quantize(CENT, rounding=ROUND_HALF_UP)
            interstate = bool(order.address.get("state_code") and profile.state_code and order.address["state_code"] != profile.state_code)
            cgst = Decimal("0") if interstate else (tax / 2).quantize(CENT, rounding=ROUND_HALF_UP)
            sgst = Decimal("0") if interstate else tax - cgst
            igst = tax if interstate else Decimal("0")
            snapshots.append({"description": "Delivery fee", "sac": profile.sac, "quantity": 1,
                              "unit_price": str(fee), "taxable": str(base), "tax_rate": str(rate), "tax": str(tax),
                              "cgst": str(cgst), "sgst": str(sgst), "igst": str(igst)})
            taxable_total += base
            cgst_total += cgst
            sgst_total += sgst
            igst_total += igst

        raw_total = taxable_total + cgst_total + sgst_total + igst_total
        payable = raw_total.quantize(RUPEE, rounding=ROUND_HALF_UP) if profile.round_total else raw_total
        # Legacy orders have no pricing snapshot. If their exact line/fee sum
        # already equals the agreed total, a later rounding preference must not
        # turn e.g. 589.98 into 590.00 when the invoice is finally issued.
        if not order.pricing and raw_total == Decimal(order.total):
            payable = raw_total
        if payable != Decimal(order.total):
            raise ValueError("Bill total does not match the saved order. Check tax, rounding and order totals before issuing.")
        round_off = (payable - raw_total).quantize(CENT)
        fy, seq, number = allocate_number(order.tenant, day=timezone.localdate())
        from apps.orders.references import assign_invoice_reference
        buyer_data['order_no'] = assign_invoice_reference(order, fy, seq)
        buyer_data['payment_status_at_issue'] = 'unpaid' if unpaid else 'paid'
        return Invoice.objects.create(
            kind=kind, series=InvoiceSeries.BILL, number=number, financial_year=fy, sequence_no=seq,
            order=order, seller=_seller_snapshot(order.tenant, profile), buyer=buyer_data,
            lines=snapshots, taxable=taxable_total, cgst=cgst_total, sgst=sgst_total, igst=igst_total,
            round_off=round_off, total=payable, amount_words=_amount_words(payable),
            payment_mode=order.payment_mode, payment_ref='' if unpaid else (order.payment_reference or order.external_ref),
        )


@transaction.atomic
def issue_credit_note(invoice, amount=None, *, reason=""):
    """Issue an immutable full or partial credit note against an invoice."""
    original = Invoice.all_tenants.select_for_update().get(pk=invoice.pk)
    amount = Decimal(amount if amount is not None else original.total).quantize(CENT)
    if amount <= 0 or amount > original.total:
        raise ValueError("Credit amount must be positive and no greater than the original bill.")
    with tenant_context(original.tenant):
        fy, seq, number = allocate_number(original.tenant, InvoiceSeries.CREDIT)
        ratio = amount / original.total
        lines = []
        for line in original.lines:
            scaled = dict(line)
            for key in ("taxable", "tax", "cgst", "sgst", "igst"):
                scaled[key] = str((Decimal(str(line.get(key, "0"))) * ratio).quantize(CENT, rounding=ROUND_HALF_UP))
            lines.append(scaled)
        totals = {key: (getattr(original, key) * ratio).quantize(CENT, rounding=ROUND_HALF_UP)
                  for key in ("taxable", "cgst", "sgst", "igst")}
        raw = sum(totals.values(), Decimal("0"))
        rounded = raw.quantize(RUPEE, rounding=ROUND_HALF_UP) if original.round_off else raw
        return Invoice.objects.create(
            kind=InvoiceKind.CREDIT_NOTE, series=InvoiceSeries.CREDIT, number=number,
            financial_year=fy, sequence_no=seq, order=original.order, original=original,
            seller=original.seller, buyer=original.buyer, lines=lines,
            taxable=totals["taxable"], cgst=totals["cgst"], sgst=totals["sgst"], igst=totals["igst"],
            round_off=(amount - raw).quantize(CENT), total=amount,
            amount_words=_amount_words(amount), payment_mode=original.payment_mode,
            payment_ref=reason[:120],
        )


@transaction.atomic
def request_bill(*, phone, customer=None, order=None, details="", wants_gst=False, gst_details=None):
    """Create a per-phone rate-limited customer bill request."""
    from .models import InvoiceRequest

    tenant = order.tenant if order else customer.tenant if customer else None
    if tenant is None:
        raise ValueError("A tenant-owned customer or order is required.")
    with tenant_context(tenant):
        # Serialize per-kitchen request admission so concurrent webhook requests
        # cannot all pass the daily limit using the same count.
        Tenant.objects.select_for_update().get(pk=tenant.pk)
        profile = BillingProfile.objects.get(tenant=tenant)
        today = timezone.localdate()
        count = InvoiceRequest.objects.filter(phone=phone, created_at__date=today).count()
        if count >= profile.bill_request_daily_limit:
            raise ValueError("The daily bill request limit has been reached.")
        return InvoiceRequest.objects.create(
            customer=customer, phone=phone, order=order, details=details,
            wants_gst=wants_gst, gst_details=gst_details or {},
        )


@transaction.atomic
def fulfil_request(request, order):
    """Issue the requested order bill and mark the request fulfilled atomically."""
    from .models import InvoiceRequest, InvoiceRequestStatus

    locked = InvoiceRequest.all_tenants.select_for_update().get(pk=request.pk)
    if locked.status != InvoiceRequestStatus.OPEN:
        if locked.invoice_id:
            return locked.invoice
        raise ValueError("Only open bill requests can be fulfilled.")
    if locked.tenant_id != order.tenant_id:
        raise ValueError("The bill request and order must belong to the same kitchen.")
    invoice = issue_bill(order, gst_details=locked.gst_details if locked.wants_gst else None)
    locked.invoice = invoice
    locked.order = order
    locked.status = InvoiceRequestStatus.FULFILLED
    locked.resolved_at = timezone.now()
    locked.save(update_fields=["invoice", "order", "status", "resolved_at"])
    return invoice


def validate_billing_profile(profile):
    """Validate persisted settings too, including profiles created before the owner UI."""
    import re
    missing = [label for field, label in [("legal_name", "legal business name"),
               ("address", "business address"), ("state", "state"),
               ("state_code", "state code"), ("fssai_no", "FSSAI number")]
               if not getattr(profile, field).strip()]
    if missing:
        raise ValueError("Complete Billing Settings: " + ", ".join(missing) + ".")
    if not re.fullmatch(r"[0-9]{14}", profile.fssai_no):
        raise ValueError("Enter a 14-digit FSSAI number.")
    if not re.fullmatch(r"[0-9]{2}", profile.state_code):
        raise ValueError("Enter a two-digit state code.")
    if profile.gst_mode != "unregistered":
        if not re.fullmatch(r"[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]", profile.gstin):
            raise ValueError("Enter a valid GSTIN for a GST-registered business.")
        if profile.gstin[:2] != profile.state_code:
            raise ValueError("GSTIN and seller state code must match.")
    if not Decimal("0") <= profile.tax_rate <= Decimal("100"):
        raise ValueError("Tax rate must be between 0 and 100.")
    profile.full_clean()


@transaction.atomic
def confirm_payment(order, *, actor, reference=""):
    """Record staff-confirmed receipt once; settings errors never undo real payment."""
    from apps.orders.models import OrderEvent, OrderStatus
    order = Order.objects.select_for_update().get(pk=order.pk)
    if (order.payment_mode == "online" or hasattr(order, "online_payment")) and actor != "razorpay":
        raise ValueError("Verify this payment through Razorpay; it cannot be manually marked paid.")
    if order.payment_status == PaymentStatus.PAID:
        return order
    if order.status == OrderStatus.CANCELLED or order.payment_status == PaymentStatus.REFUNDED:
        raise ValueError("Cancelled or refunded orders cannot be marked paid.")
    order.payment_status = PaymentStatus.PAID
    order.payment_reference = reference
    order.save(update_fields=["payment_status", "payment_reference"])
    OrderEvent.objects.create(order=order, from_status=order.status, to_status=order.status,
                             actor=actor[:60], note=("Payment receipt confirmed. " + reference)[:200])
    return order


@transaction.atomic
def collect_on_delivery(order, *, actor):
    """Record manual-payment collection later; never reverse or bypass online payment."""
    from apps.orders.models import OrderEvent, OrderStatus, PaymentMode
    order = Order.objects.select_for_update().get(pk=order.pk)
    if order.payment_mode == PaymentMode.ONLINE or hasattr(order, 'online_payment'):
        raise ValueError('Online website payments must be verified by the payment provider.')
    if order.payment_status in (PaymentStatus.PAID, PaymentStatus.REFUNDED) or order.status == OrderStatus.CANCELLED:
        raise ValueError('Paid, refunded or cancelled orders cannot be changed to unpaid.')
    invoice = order.invoices.exclude(kind=InvoiceKind.CREDIT_NOTE).first()
    if invoice and invoice.buyer.get('payment_status_at_issue') != 'unpaid':
        raise ValueError('An issued paid bill cannot be changed to unpaid.')
    if order.payment_mode != PaymentMode.COD or order.payment_status != PaymentStatus.COD_PENDING:
        order.payment_mode = PaymentMode.COD
        order.payment_status = PaymentStatus.COD_PENDING
        order.save(update_fields=['payment_mode', 'payment_status'])
        OrderEvent.objects.create(order=order, from_status=order.status, to_status=order.status,
                                 actor=actor[:60], note='Payment not received. Collect on delivery; confirm actual receipt separately.')
    return order


@transaction.atomic
def issue_cod_invoice(order, *, actor):
    """Choose COD and issue one unpaid invoice in one retry-safe transaction."""
    order = Order.objects.select_for_update().get(pk=order.pk)
    existing = order.invoices.exclude(kind=InvoiceKind.CREDIT_NOTE).first()
    if existing:
        return existing
    order = collect_on_delivery(order, actor=actor)
    return issue_bill(order, allow_unpaid=True)


@transaction.atomic
def create_staff_order(tenant, *, name, phone, channel, payment_mode, requested,
                       token, actor, address="", zone=None, delivery_date=None, fulfilment_method="", city="", state="Tamil Nadu", country="India", postal_code="", discount=None):
    """Capture a phone/counter/chat booking with live prices and a retry-safe key."""
    from apps.orders.models import OrderSource, OrderEvent, PaymentMode
    from apps.orders.services import generate_order_number, get_or_create_customer
    from apps.tenancy.context import get_current_tenant
    if get_current_tenant() != tenant:
        raise ValueError("Use the kitchen's billing portal to create an order.")
    if channel not in (Channel.MANUAL, Channel.WHATSAPP):
        raise ValueError("Staff orders must be manual or WhatsApp bookings.")
    if payment_mode not in (PaymentMode.MANUAL, PaymentMode.COD):
        raise ValueError("Choose a supported payment mode.")
    # Serialize retries for a kitchen, including two submissions arriving together.
    Tenant.objects.select_for_update().get(pk=tenant.pk)
    external_ref = "billing:" + token
    existing = Order.objects.filter(external_ref=external_ref).first()
    if existing:
        return existing
    from datetime import date
    if not isinstance(delivery_date, date):
        raise ValueError('Choose a delivery date before saving the booking.')
    if not zone and fulfilment_method not in ('collection', 'courier'):
        raise ValueError("Select a delivery area or explicitly choose collection / takeaway.")
    if zone and fulfilment_method in ('collection', 'courier'):
        raise ValueError("Choose one delivery area or collection method.")
    from apps.catalog.models import MenuSchedule
    from apps.delivery.policies import validate_combination,restriction_message,snacks_delivery_quote
    quantities = {}
    categories = {}
    for request_line in requested:
        item_id,quantity = request_line[:2]
        meal = request_line[2] if len(request_line)>2 else ''
        if not isinstance(quantity,int) or not 1<=quantity<=999:
            raise ValueError('Quantities must be between 1 and 999.')
        item = MenuItem.objects.filter(pk=item_id,active=True).first()
        if item is None:
            raise ValueError('An item is unavailable. Reload the form and choose active items.')
        from apps.catalog.library import meal_keys
        assigned = set(meal_keys(item))
        if meal and item.fulfilment=='courier' and meal!='snacks':
            raise ValueError('Packed Snacks products must use the Snacks food category.')
        if meal and assigned and item.fulfilment=='scheduled' and meal not in assigned:
            raise ValueError('This product is not assigned to the selected food category.')
        if not meal:
            meal = 'snacks' if item.fulfilment=='courier' else next(iter(assigned)) if len(assigned)==1 else 'unclassified'
        if meal not in ('breakfast','lunch','dinner','snacks','unclassified'):
            raise ValueError('Choose a valid food category.')
        if zone and meal=='unclassified' and assigned:
            raise ValueError('Choose the food category for each meal before selecting delivery.')
        from apps.catalog.inventory import decorate
        from apps.catalog.models import Slot
        decorate(item,delivery_date or timezone.localdate(),Slot.objects.filter(key=meal).first() if item.fulfilment=='scheduled' else None)
        if not item.in_stock:raise ValueError('An item is unavailable for this meal and date.')
        key=(item_id,meal);quantities[key]=quantities.get(key,0)+quantity;categories[key]=item
    if not quantities or len(quantities)>50 or any(q>999 for q in quantities.values()):
        raise ValueError('Choose 1 to 50 items, with at most 999 of each.')
    from apps.catalog.ordering import validate_category_order
    keys={key[1] for key in quantities if key[1]!='unclassified'}
    from apps.orders.services import OrderError
    try:
        validate_category_order(pk for pk, meal in quantities)
        validate_combination(keys)
    except OrderError as exc:
        raise ValueError(str(exc))
    lines=[{'item_id':pk,'name':categories[(pk,meal)].name,'quantity':q,
            'unit_price':str(categories[(pk,meal)].price),'line_total':str(categories[(pk,meal)].price*q),
            'meal_key':meal,'meal_label':meal.title(),'category_id':categories[(pk,meal)].category_id,
            'category_name':categories[(pk,meal)].category.name if categories[(pk,meal)].category_id else '',
            'is_veg':categories[(pk,meal)].is_veg} for (pk,meal),q in quantities.items()]
    subtotal = sum((Decimal(line["line_total"]) for line in lines), Decimal("0"))
    fee = Decimal("0")
    snapshot = {"line1": address, "fulfilment": "Collection"}
    if fulfilment_method == "courier":
        if keys != {"snacks"} or not address.strip() or not city.strip():
            raise ValueError("Courier orders require only Snacks, a delivery address and city.")
        snapshot={"line1":address,"city":city,"state":state,"country":country or "India","pincode":postal_code,"recipient_name":name,"phone":phone}
        try:
            quote=snacks_delivery_quote(tenant,snapshot)
        except OrderError as exc:
            raise ValueError(str(exc))
        if not getattr(quote,"deferred",False):
            raise ValueError("Select the approved local delivery area for this address.")
        from apps.delivery.address import state_code
        snapshot["state_code"]=state_code(country,state)
        snapshot["courier_deferred"]=True
    elif zone:
        from apps.delivery.models import DeliveryZone
        zone = DeliveryZone.objects.filter(pk=zone.pk, active=True).first()
        if zone is None:
            raise ValueError("Choose an active delivery area.")
        message=restriction_message(zone.pincode,keys,area_id=zone.pk)
        if message:
            raise ValueError(message)
        if not address.strip():
            raise ValueError("A delivery address is required.")
        if subtotal < zone.min_order:
            raise ValueError(f"This delivery area requires a minimum order of ₹{zone.min_order}.")
        fee = zone.delivery_fee
        snapshot = {"line1": address, "area": zone.area_name, "pincode": zone.pincode, "zone_id": zone.pk, "city": city, "state": state or "Tamil Nadu", "country": country or "India"}
    discount = Decimal("0") if discount is None else discount
    if (not isinstance(discount, Decimal) or not discount.is_finite()
            or not 0 <= discount <= min(subtotal, Decimal("999999.99"))
            or discount != discount.quantize(CENT)):
        raise ValueError("Enter an order discount in rupees up to the items subtotal, with at most two decimal places.")
    pricing = {}
    total = subtotal + fee
    if discount:
        quote = checkout_totals(tenant, lines, fee, order_discount=discount)
        total, pricing = quote["total"], quote["pricing"]
    if total <= 0 or total >= Decimal("100000000"):
        raise ValueError("Order total must be positive and below ₹10 crore.")
    snapshot.update(recipient_name=name, phone=phone)
    customer = get_or_create_customer(tenant, phone=phone, name=name, channel=channel)
    for _ in range(5):
        try:
            with transaction.atomic():
                order = Order.objects.create(customer=customer, order_no=generate_order_number(tenant),
                    channel=channel, source=OrderSource.OWNER if channel == Channel.MANUAL else OrderSource.WA_CHAT,
                    fulfilment="courier" if fulfilment_method=="courier" else "scheduled", payment_mode=payment_mode, payment_status=PaymentStatus.COD_PENDING if payment_mode == PaymentMode.COD else PaymentStatus.PENDING,
                    items=lines, address=snapshot, delivery_date=delivery_date, subtotal=subtotal, delivery_fee=fee,
                    discount=discount, total=total, pricing=pricing,
                    external_ref=external_ref)
            break
        except IntegrityError:
            continue
    else:
        raise ValueError("Could not allocate an order number. Please try again.")
    from apps.catalog.inventory import reserve
    reserve(order)
    OrderEvent.objects.create(order=order, to_status=order.status, actor=actor[:60],
                              note="Booking entered by staff in billing portal.")
    if snapshot.get("courier_deferred"):
        from apps.orders.courier import prepare_courier_charge
        prepare_courier_charge(order)
    return order


def staff_catalog():
    """Group active catalog choices by their configured meal schedules, not names."""
    from django.db.models import Prefetch, Q
    from apps.catalog.models import MenuSchedule
    schedules = MenuSchedule.objects.filter(available=True, slot__active=True).select_related("slot")
    result = []
    for item in MenuItem.objects.filter(active=True).filter(Q(fulfilment="scheduled")|Q(in_stock=True)).select_related("category").prefetch_related(
            Prefetch("schedule", queryset=schedules, to_attr="billing_schedules")).order_by("name"):
        from apps.catalog.library import meal_keys
        groups = meal_keys(item) if item.fulfilment == 'scheduled' else ['snacks']
        result.append({"id": item.pk, "name": item.name, "price": str(item.price),
                       "category": item.category.name if item.category else "", "groups": groups or ["other"]})
    from apps.catalog.ordering import category_order_groups
    separate = category_order_groups(entry['id'] for entry in result)
    for entry in result:
        entry['separate_order_groups'] = separate.get(entry['id'], [])
    return result


def customer_phone_variants(phone):
    """Match local Indian numbers and their +91 form without suffix matching."""
    import re
    digits = re.sub(r'[\s()+-]', '', str(phone or ''))
    if not re.fullmatch(r'[0-9]{10,15}', digits):
        raise ValueError('Enter a phone number with 10 to 15 digits.')
    variants = {digits, '+' + digits}
    if len(digits) == 10:
        variants.update({'91' + digits, '+91' + digits})
    elif len(digits) == 12 and digits.startswith('91'):
        variants.add(digits[2:])
    return variants


def lookup_staff_customer(phone):
    """Read saved details within the current kitchen; never change an old order."""
    from apps.orders.models import Customer, Address, Order
    from apps.delivery.models import DeliveryZone
    customers = Customer.objects.filter(phone__in=customer_phone_variants(phone))
    customer = customers.first()
    if customer is None:
        return {'found': False}
    orders = Order.objects.filter(customer__in=customers).exclude(status='cancelled').select_related('customer').order_by('-placed_at', '-pk')
    latest = orders.first()
    delivery = orders.filter(address__line1__isnull=False).exclude(address__line1='').first()
    snapshot = delivery.address if delivery else {}
    if not snapshot:
        saved = Address.objects.filter(customer__in=customers).select_related('zone').first()
        snapshot = saved.as_snapshot() if saved else {}
    name = (latest.address.get('recipient_name') if latest else '') or (latest.customer.name if latest else customer.name)
    zone = None
    if snapshot.get('pincode') and not snapshot.get('courier_deferred'):
        zones = DeliveryZone.objects.filter(active=True, pincode=snapshot['pincode'])
        if snapshot.get('fulfilment') == 'Collection':
            zones = zones.none()
        if str(snapshot.get('zone_id', '')).isdigit():
            zone = zones.filter(pk=snapshot['zone_id']).first()
        if not zone and snapshot.get('area'):
            zone = zones.filter(area_name=snapshot['area']).first()
        elif zones.count() == 1:
            zone = zones.first()
    details = {
        'name': name,
        'address': '\n'.join(str(snapshot[key]) for key in ('line1', 'line2', 'landmark') if snapshot.get(key)),
        'city': snapshot.get('city', ''), 'state': snapshot.get('state') or 'Tamil Nadu',
        'country': snapshot.get('country') or 'India', 'postal_code': zone.pincode if zone else snapshot.get('pincode', ''),
        'zone': str(zone.pk) if zone else 'courier' if snapshot.get('courier_deferred') else '',
        'fulfilment_method': 'courier' if snapshot.get('courier_deferred') else 'local',
    }
    return {'found': True, 'details': details,
            'needs_area_selection': bool(not zone and not snapshot.get('courier_deferred'))}
