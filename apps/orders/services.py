"""Order creation — the single entry point for every channel.

The website calls this. The WhatsApp flow will call this. Neither one gets to
decide what anything costs: every line is re-priced from the live menu here,
so a stale price in a browser session or a WhatsApp payload cannot decide what
a customer pays.

Failures raise typed errors the caller turns into a message. They are
exceptions rather than return codes because an order that cannot be created
must not be half-created.
"""
import random
from dataclasses import dataclass
from datetime import date as date_cls
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.catalog.models import MenuItem, Slot
from apps.catalog.services import resolve_menu, slot_is_open, customer_slot_is_open
from apps.delivery.services import zones_for_pincode

from .models import (
    STATUS_FLOW,
    TERMINAL,
    Address,
    Channel,
    Customer,
    Order,
    OrderEvent,
    OrderStatus,
    OrderSource,
    PaymentMode,
    PaymentStatus,
)


class OrderError(Exception):
    """Base for anything that stops an order being created."""


class KitchenNotAccepting(OrderError): ...
class SlotClosed(OrderError): ...
class EmptyOrder(OrderError): ...
class ItemNotOnMenu(OrderError): ...
class NotServiceable(OrderError): ...
class BelowMinimum(OrderError):
    def __init__(self, shortfall: Decimal, minimum: Decimal):
        self.shortfall, self.minimum = shortfall, minimum
        super().__init__(f"₹{shortfall:.0f} below the ₹{minimum:.0f} minimum")
class InvalidTransition(OrderError): ...


@dataclass(frozen=True)
class RequestedLine:
    """What a caller asked for. Deliberately carries no price."""
    item_id: int
    quantity: int
    slot_key: str = ""


def generate_order_number(tenant, on_date: date_cls | None = None) -> str:
    """A customer-facing reference, e.g. ANNAM-20260907-4812.

    Gaps are fine here — this is a reference, not an invoice series. Invoice
    numbers must be gapless and are allocated separately, under a row lock,
    which is why they wait for PostgreSQL.
    """
    on_date = on_date or timezone.localdate()
    prefix = tenant.slug.upper()[:10]
    return f"{prefix}-{on_date:%Y%m%d}-{random.randint(1000, 9999)}"


def _priced_menu(delivery_date: date_cls, slot: Slot) -> dict:
    return {entry.item.id: entry for entry in resolve_menu(delivery_date, slot)}


def price_lines(requested, *, delivery_date: date_cls, slot: Slot):
    """Turn requested quantities into priced snapshot lines.

    Raises rather than silently dropping: a caller asking for something that
    isn't on the menu has a stale page, and quietly shipping a smaller order
    than someone thought they placed is worse than telling them.
    """
    requested = list(requested)
    from apps.catalog.ordering import validate_category_order
    validate_category_order(w.item_id for w in requested if w.quantity > 0)
    if not requested:
        raise EmptyOrder("An order needs at least one item.")

    priced = _priced_menu(delivery_date, slot)
    lines, subtotal = [], Decimal("0")

    for want in requested:
        if want.quantity <= 0:
            continue
        entry = priced.get(want.item_id)
        if entry is None:
            raise ItemNotOnMenu(f"Item {want.item_id} is not on this menu.")
        from apps.catalog.inventory import state
        bucket = state(entry.item, delivery_date, slot)
        if bucket and bucket.tracked and want.quantity > bucket.remaining:
            raise OrderError(f'Not enough stock for {entry.item.name}. Available: {bucket.remaining}.')
        line_total = entry.price * want.quantity
        subtotal += line_total
        lines.append({
            "item_id": entry.item.id,
            "name": entry.item.name,
            "unit_price": str(entry.price),
            "quantity": want.quantity,
            "line_total": str(line_total),
            "is_veg": entry.item.is_veg,
            "meal_key": slot.key, "meal_label": slot.label,
            "category_id": entry.item.category_id,
            "category_name": entry.item.category.name if entry.item.category_id else '',
        })

    if not lines:
        raise EmptyOrder("An order needs at least one item.")
    return lines, subtotal


def price_courier_lines(requested):
    """Price courier goods directly from the active tenant catalog."""
    requested = list(requested)
    from apps.catalog.ordering import validate_category_order
    validate_category_order(w.item_id for w in requested if w.quantity > 0)
    if not requested:
        raise EmptyOrder("An order needs at least one item.")
    ids = {line.item_id for line in requested if line.quantity > 0}
    items = MenuItem.objects.filter(pk__in=ids, active=True, in_stock=True, fulfilment="courier")
    by_id = {item.pk: item for item in items}
    lines, subtotal = [], Decimal("0")
    for want in requested:
        if want.quantity <= 0:
            continue
        item = by_id.get(want.item_id)
        if item is None:
            raise ItemNotOnMenu(f"Item {want.item_id} is not an active courier item.")
        from apps.catalog.inventory import state
        bucket = state(item)
        if bucket and bucket.tracked and want.quantity > bucket.remaining:
            raise OrderError(f'Not enough stock for {item.name}. Available: {bucket.remaining}.')
        line_total = item.price * want.quantity
        subtotal += line_total
        lines.append({
            "item_id": item.pk, "name": item.name,
            "unit_price": str(item.price), "quantity": want.quantity,
            "line_total": str(line_total), "is_veg": item.is_veg,
            "meal_key": "snacks", "meal_label": "Snacks", "category_id": item.category_id,
            "category_name": item.category.name if item.category_id else '',
        })
    if not lines:
        raise EmptyOrder("An order needs at least one item.")
    return lines, subtotal


def price_combined_lines(requested, *, delivery_date, now=None, check_windows=False):
    from apps.delivery.policies import validate_combination
    requested = list(requested)
    from apps.catalog.ordering import validate_category_order
    validate_category_order(w.item_id for w in requested if w.quantity > 0)
    keys = {w.slot_key for w in requested}
    validate_combination(keys)
    lines, subtotal = [], Decimal('0')
    for want in requested:
        item = MenuItem.objects.filter(pk=want.item_id).first()
        if item and item.fulfilment == 'courier' and want.slot_key == 'snacks':
            part, amount = price_courier_lines([want])
        else:
            slot = Slot.objects.filter(key=want.slot_key, active=True).first()
            if slot is None:
                raise ItemNotOnMenu('Choose a valid food category.')
            if check_windows and not customer_slot_is_open(slot,delivery_date,now=now):
                raise SlotClosed(f'Ordering is not open for {slot.label} on this delivery date.')
            part, amount = price_lines([want], delivery_date=delivery_date,slot=slot)
        lines.extend(part)
        subtotal += amount
    if not lines:
        raise EmptyOrder('An order needs at least one item.')
    return lines, subtotal


def get_or_create_customer(tenant, *, phone: str, name: str = "",
                           email: str = "", channel: str = Channel.WEB) -> Customer:
    customer, created = Customer.objects.get_or_create(
        phone=phone,
        defaults={"name": name, "email": email, "source": channel, "tenant": tenant},
    )
    changed = []
    if not created:
        customer.last_seen = timezone.now()
        changed.append("last_seen")
        if name and not customer.name:
            customer.name = name
            changed.append("name")
        if email and not customer.email:
            customer.email = email
            changed.append("email")
        customer.save(update_fields=changed)
    return customer


@transaction.atomic
def create_order(tenant, *, customer: Customer, requested, slot: Slot | None = None,
                 delivery_date: date_cls | None = None, address: Address | None = None,
                 address_snapshot: dict | None = None,
                 channel: str = Channel.WEB, source: str | None = None,
                 payment_mode: str = PaymentMode.ONLINE, now=None,
                 external_ref: str = "", website_checkout: bool = False) -> Order:
    """Create one order, or raise. Both channels come through here.

    Validates in the order a customer would hit the problems: is the kitchen
    open for business, is this slot still orderable, is the food actually on
    the menu, do we deliver there, and is it worth sending a rider for.
    """
    if not tenant.can_take_orders:
        raise KitchenNotAccepting("This kitchen isn't accepting orders right now.")
    requested = list(requested)
    if not requested or not any(line.quantity > 0 for line in requested):
        raise EmptyOrder("An order needs at least one item.")
    if external_ref:
        existing = Order.objects.filter(external_ref=external_ref).first()
        if existing:
            return existing
    source = source or {Channel.WEB: OrderSource.STOREFRONT,
                        Channel.WHATSAPP: OrderSource.WA_CHAT,
                        Channel.MANUAL: OrderSource.OWNER}[channel]
    if source not in OrderSource.values or payment_mode not in PaymentMode.values:
        raise OrderError("Unknown order source or payment mode.")

    requested_ids = {line.item_id for line in requested}
    fulfillments = set(MenuItem.objects.filter(pk__in=requested_ids).values_list("fulfilment",flat=True))
    if fulfillments == {'courier'}:
        fulfilment = 'courier'
        lines, subtotal = price_courier_lines(requested)
        delivery_date = None
        slot = None
        keys = ['snacks']
    else:
        fulfilment = 'scheduled'
        if slot is None or delivery_date is None:
            raise OrderError('Scheduled orders need a slot and delivery date.')
        requested = [RequestedLine(w.item_id,w.quantity,w.slot_key or slot.key) for w in requested]
        if not website_checkout and not slot_is_open(slot,delivery_date,now=now):
            raise SlotClosed(f'Ordering for {slot.label.lower()} has closed.')
        lines, subtotal = price_combined_lines(requested,delivery_date=delivery_date,now=now,check_windows=website_checkout)
        keys = {line['meal_key'] for line in lines}
    snapshot = address_snapshot or (address.as_snapshot() if address else None)
    if not snapshot or (not snapshot.get('pincode') and fulfilment != 'courier'):
        raise NotServiceable('A delivery address is required.')
    from apps.delivery.policies import select_zone, snacks_delivery_quote
    if website_checkout and fulfilment == 'courier':
        zone = snacks_delivery_quote(tenant,snapshot)
    else:
        try:
            zone = select_zone(snapshot.get('pincode'),keys,zone_id=snapshot.get('zone_id'),area_name=snapshot.get('area'))
        except OrderError as exc:
            raise NotServiceable(str(exc)) from exc
    snapshot = {**snapshot, 'courier_deferred': bool(getattr(zone,'deferred',False))}
    if subtotal < zone.min_order:
        raise BelowMinimum(zone.min_order - subtotal, zone.min_order)
    snapshot = {**snapshot, "area": zone.area_name}
    delivery_fee = zone.delivery_fee
    total = subtotal + delivery_fee
    pricing = {}
    if website_checkout:
        from apps.billing.pricing import checkout_totals
        quote = checkout_totals(tenant, lines, delivery_fee)
        total, pricing = quote['total'], quote['pricing']

    # order_no carries a random suffix, so a collision is possible but rare;
    # retry rather than failing a customer's checkout over it.
    for _ in range(5):
        try:
            with transaction.atomic():
                order = Order.objects.create(
                    tenant=tenant,
                    order_no=generate_order_number(tenant, delivery_date),
                    customer=customer, channel=channel, source=source,
                    payment_mode=payment_mode,
                    fulfilment=fulfilment, external_ref=external_ref,
                    slot=slot, delivery_date=delivery_date,
                    items=lines, address=snapshot,
                    subtotal=subtotal, delivery_fee=delivery_fee, total=total, pricing=pricing,
                )
            break
        except IntegrityError:
            if external_ref:
                duplicate = Order.objects.filter(external_ref=external_ref).first()
                if duplicate:
                    return duplicate
            continue
    else:
        raise OrderError("Could not allocate an order number. Please try again.")

    from apps.catalog.inventory import reserve
    reserve(order)
    OrderEvent.objects.create(
        tenant=tenant, order=order, from_status="",
        to_status=OrderStatus.PLACED, actor=f"customer:{channel}",
    )
    if snapshot.get('courier_deferred'):
        from .courier import prepare_courier_charge
        prepare_courier_charge(order)
    return order


@transaction.atomic
def advance_status(order: Order, to_status: str, *, actor: str, note: str = "") -> Order:
    """Move an order forward, or cancel it. Anything else is refused.

    Statuses never move backwards. A kitchen that has told a customer their
    food is out for delivery cannot quietly rewind to "preparing"."""
    if order.status == to_status:
        return order
    if order.is_terminal:
        raise InvalidTransition(f"{order.order_no} is already {order.get_status_display().lower()}.")
    if to_status != OrderStatus.CANCELLED and to_status not in STATUS_FLOW[order.status]:
        raise InvalidTransition(
            f"{order.order_no} cannot go from {order.status} to {to_status}."
        )

    if to_status == OrderStatus.CANCELLED:
        from apps.catalog.inventory import release
        release(order)
    previous = order.status
    order.status = to_status
    fields = ["status"]
    if to_status == OrderStatus.CANCELLED and note:
        order.cancelled_reason = note
        fields.append("cancelled_reason")
    order.save(update_fields=fields)

    OrderEvent.objects.create(
        tenant=order.tenant, order=order,
        from_status=previous, to_status=to_status, actor=actor, note=note,
    )
    return order
