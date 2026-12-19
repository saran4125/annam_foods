"""Resolve website offers against the catalog and freeze the winning savings."""
from decimal import Decimal, ROUND_HALF_UP

from django.utils import timezone

from .library import MEALS, belongs_to_family
from .models import MenuCategory, MenuItem, WebsiteOffer
from .services import category_families

CENT = Decimal("0.01")


class WebsiteOffers:
    def __init__(self, day=None):
        day = day or timezone.localdate()
        self.rules = []
        offers = WebsiteOffer.objects.filter(active=True, starts_on__lte=day, ends_on__gte=day)
        families = None
        for offer in offers.order_by("pk").prefetch_related("products", "categories"):
            products = {item.pk for item in offer.products.all()}
            meals, family = set(), set()
            shop = False
            for category in offer.categories.all():
                if category.slug in MEALS:
                    meals.add(category.slug)
                elif category.slug == "shop":
                    shop = True
                else:
                    if families is None:
                        families = category_families(list(MenuCategory.objects.all()))
                    family.update(families.get(category.pk, {category.pk}))
            self.rules.append((offer, products, meals, shop, family))

    def match(self, item, unit_price, meal_key=""):
        best = None
        for offer, products, meals, shop, family in self.rules:
            if not (item.pk in products or meal_key in meals or
                    (shop and item.fulfilment == "courier") or belongs_to_family(item, family)):
                continue
            percentage = offer.kind == WebsiteOffer.Kind.PERCENT
            amount = unit_price * offer.value / 100 if percentage else offer.value
            savings = min(unit_price, amount.quantize(CENT, rounding=ROUND_HALF_UP))
            if savings > 0 and (best is None or savings > best["unit_savings"]):
                best = {
                    "name": offer.name,
                    "value": offer.value if percentage else savings,
                    "percentage": percentage,
                    "starts_on": offer.starts_on,
                    "ends_on": offer.ends_on,
                    "unit_savings": savings,
                    "price": unit_price - savings,
                }
        return best

    def apply(self, lines):
        items = MenuItem.objects.in_bulk({line["item_id"] for line in lines}) if self.rules else {}
        for line in lines:
            item = items.get(line["item_id"])
            offer = self.match(item, Decimal(line["unit_price"]), line.get("meal_key", "")) if item else None
            if offer:
                amount = offer["unit_savings"] * line["quantity"]
                line.update(
                    line_total=str(Decimal(line["line_total"]) - amount),
                    discount_amount=str(amount),
                    offer_name=offer["name"],
                    offer_value=str(offer["value"]),
                    offer_percentage=offer["percentage"],
                    offer_starts_on=offer["starts_on"].isoformat(),
                    offer_ends_on=offer["ends_on"].isoformat(),
                )
        return sum((Decimal(line["line_total"]) for line in lines), Decimal("0"))
