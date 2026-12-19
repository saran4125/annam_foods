"""Checkout totals use the same per-line tax and rounding rules as bills."""
from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal('.01')


def allocate_order_discount(lines, discount):
    """Apportion an order discount for tax, preserving every paisa."""
    amounts = [Decimal(line["line_total"]) for line in lines]
    subtotal = outstanding_gross = sum(amounts, Decimal("0"))
    if not discount.is_finite() or discount < 0 or discount > subtotal:
        raise ValueError("The order discount must be between zero and the items subtotal.")
    remaining = discount
    for gross in amounts:
        outstanding_gross -= gross
        proportional = (discount * gross / subtotal).quantize(CENT, rounding=ROUND_HALF_UP) if subtotal else Decimal("0")
        share = min(remaining, gross, max(proportional, remaining - outstanding_gross))
        remaining -= share
        yield share


def checkout_totals(tenant, lines, fee, *, order_discount=Decimal("0")):
    profile = tenant.billing_profile
    settings = {key: getattr(profile, key) for key in
                ('gst_mode', 'prices_include_tax', 'round_total', 'delivery_fee_taxable')}
    settings['tax_rate'] = str(profile.tax_rate)
    regular = profile.gst_mode == 'regular'
    extra_tax = tax_total = Decimal('0')
    from apps.catalog.models import MenuItem
    items = {item.pk: item for item in MenuItem.objects.filter(pk__in=[line['item_id'] for line in lines])}
    for line, discount in zip(lines, allocate_order_discount(lines, order_discount)):
        item = items[line['item_id']]
        rate = (item.tax_rate if item.tax_rate is not None else profile.tax_rate) if regular else Decimal('0')
        line['tax_rate'] = str(rate)
        line['sac'] = item.sac or profile.sac
        gross = Decimal(line['line_total']).quantize(CENT) - discount
        tax = (gross - (gross / (1 + rate / 100)).quantize(CENT, rounding=ROUND_HALF_UP)
               if profile.prices_include_tax else (gross * rate / 100).quantize(CENT, rounding=ROUND_HALF_UP))
        tax_total += tax
        if not profile.prices_include_tax:
            extra_tax += tax
    rate = profile.tax_rate if regular and profile.delivery_fee_taxable else Decimal('0')
    gross = fee.quantize(CENT)
    tax = (gross - (gross / (1 + rate / 100)).quantize(CENT, rounding=ROUND_HALF_UP)
           if profile.prices_include_tax else (gross * rate / 100).quantize(CENT, rounding=ROUND_HALF_UP))
    tax_total += tax
    if not profile.prices_include_tax:
        extra_tax += tax
    subtotal = sum((Decimal(line['line_total']) for line in lines), Decimal('0'))
    raw = subtotal - order_discount + fee + extra_tax
    total = raw.quantize(Decimal('1'), rounding=ROUND_HALF_UP) if profile.round_total else raw
    return {'subtotal': subtotal, 'delivery_fee': fee, 'tax': tax_total, 'extra_tax': extra_tax,
            'round_off': total - raw, 'total': total, 'pricing': settings}
