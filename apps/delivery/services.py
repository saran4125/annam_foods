"""Serviceability. Checked before checkout, never after payment."""
import re

from .models import DeliveryZone

_DIGITS = re.compile(r"\D+")


def normalise_pincode(raw: str) -> str:
    """Customers type '600 106', '600-106' and 'pincode 600106'.

    Annam's bot already hit this — the original regex missed space-separated
    input and silently failed to match a perfectly valid pincode.
    """
    return _DIGITS.sub("", raw or "")


def zones_for_pincode(raw_pincode: str, slot_key: str | None = None):
    """Zones serving a pincode. Empty means we don't deliver there yet."""
    pincode = normalise_pincode(raw_pincode)
    if len(pincode) != 6:
        return []
    zones = list(DeliveryZone.objects.filter(pincode=pincode, active=True))
    if slot_key:
        zones = [z for z in zones if z.serves_slot(slot_key)]
    return zones


def is_serviceable(raw_pincode: str, slot_key: str | None = None) -> bool:
    return bool(zones_for_pincode(raw_pincode, slot_key))


def save_pincode_areas(pincode, areas, *, existing_ids=()):
    """Save the submitted area rows together, preserving IDs used by checkout."""
    from django.core.exceptions import ValidationError
    from django.db import transaction
    from apps.tenancy.context import get_current_tenant

    with transaction.atomic():
        # Serialize group updates, including when adding a new pincode.
        tenant = get_current_tenant()
        type(tenant).objects.select_for_update().get(pk=tenant.pk)
        names = set()
        ids = set()
        for area in areas:
            name = area["area_name"].strip().casefold()
            if name in names:
                raise ValidationError("Use a different name for each area.")
            names.add(name)
            obj = area.get("id")
            if obj:
                if obj.pk not in existing_ids or obj.pk in ids:
                    raise ValidationError("This area does not belong to this pincode. Reload and try again.")
                ids.add(obj.pk)
        clashes = DeliveryZone.objects.filter(pincode=pincode).exclude(pk__in=ids)
        if any(z.area_name.strip().casefold() in names for z in clashes):
            raise ValidationError("An area with this name already exists for this pincode. Edit its existing entry.")
        for area in areas:
            obj = area.get("id") or DeliveryZone()
            for key in ("area_name", "delivery_fee", "min_order", "slot_keys", "active"):
                setattr(obj, key, area[key])
            obj.pincode = pincode
            obj.save()
