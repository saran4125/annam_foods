from datetime import time

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.tenancy.managers import TenantOwnedModel


class Slot(TenantOwnedModel):
    """A meal window. Each kitchen defines its own — most run breakfast,
    lunch and dinner; some add snacks or run a single all-day slot."""

    key = models.SlugField(max_length=30)
    label = models.CharField(max_length=60)
    order_cutoff = models.TimeField(
        help_text="Latest local time an order for this slot can be placed."
    )
    order_opens_at = models.TimeField(default=time(0,0), help_text="Local India time when advance ordering opens.")
    order_days_before = models.PositiveSmallIntegerField(default=1, validators=[MaxValueValidator(1)], help_text="0 opens on the delivery date; 1 opens on the previous day.")
    delivery_from = models.TimeField(null=True, blank=True)
    delivery_to = models.TimeField(null=True, blank=True)
    sort = models.PositiveSmallIntegerField(default=0)
    active = models.BooleanField(default=True)

    class Meta(TenantOwnedModel.Meta):
        ordering = ["sort", "key"]
        constraints = [
            models.UniqueConstraint(fields=["tenant", "key"], name="uniq_tenant_slot_key")
        ]

    def __str__(self):
        return self.label


class MenuCategory(TenantOwnedModel):
    """A shelf in the shop. Courier goods are browsed by category at
    /shop/<slug>/; scheduled meals are still browsed by slot on /menu/."""

    name = models.CharField(max_length=80)
    slug = models.SlugField(max_length=80, blank=True)
    description = models.TextField(blank=True)
    order_separately = models.BooleanField(default=False, help_text="Only products from this category can share an order. Includes subcategories.")
    image = models.ImageField(upload_to="categories/", blank=True)
    parent = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True, related_name="children"
    )
    sort = models.PositiveSmallIntegerField(default=0)
    active = models.BooleanField(default=True)

    class Meta(TenantOwnedModel.Meta):
        ordering = ["sort", "name"]
        verbose_name_plural = "menu categories"
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "slug"], condition=~models.Q(slug=""),
                name="uniq_tenant_category_slug",
            )
        ]

    def __str__(self):
        return self.name


class MenuItem(TenantOwnedModel):
    """A dish the kitchen can sell. Whether it's on sale on a given day is
    decided by MenuSchedule, not here."""

    category = models.ForeignKey(
        MenuCategory, on_delete=models.PROTECT, related_name="items", null=True, blank=True
    )
    name = models.CharField(max_length=120)
    retailer_id = models.CharField(max_length=80, null=True, blank=True)
    fulfilment = models.CharField(max_length=12, choices=[("scheduled", "Scheduled meal"), ("courier", "Courier goods")], default="scheduled")
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    sac = models.CharField(max_length=12, blank=True)
    description = models.TextField(blank=True)
    price = models.DecimalField(max_digits=8, decimal_places=2)
    in_stock = models.BooleanField(default=True)
    weight = models.CharField(max_length=100, blank=True, help_text="Verified pack size; leave blank when unknown.")
    admin_notes = models.TextField(blank=True, help_text="Internal review notes; never shown to customers.")
    image = models.ImageField(upload_to="menu/", blank=True)
    is_veg = models.BooleanField(default=True)
    tags = models.JSONField(default=list, blank=True)
    active = models.BooleanField(default=True)
    sort = models.PositiveSmallIntegerField(default=0)
    sort_priority = models.BigIntegerField(default=0, editable=False)
    display_positions = models.JSONField(default=dict, blank=True, editable=False)

    class Meta(TenantOwnedModel.Meta):
        ordering = ["sort", "-sort_priority", "name", "pk"]
        constraints = [models.UniqueConstraint(fields=["tenant", "retailer_id"], name="uniq_tenant_retailer_id")]

    def __str__(self):
        return self.name


class WebsiteOffer(TenantOwnedModel):
    class Kind(models.TextChoices):
        PERCENT = "percent", "Percentage off"
        FIXED = "fixed", "Fixed amount off each item"

    name = models.CharField(max_length=100)
    kind = models.CharField(max_length=7, choices=Kind.choices)
    value = models.DecimalField(max_digits=8, decimal_places=2, help_text="Enter a percentage or rupee amount.")
    starts_on = models.DateField()
    ends_on = models.DateField()
    active = models.BooleanField(default=True)
    products = models.ManyToManyField(MenuItem, blank=True, related_name="+")
    categories = models.ManyToManyField(MenuCategory, blank=True, related_name="+")

    class Meta(TenantOwnedModel.Meta):
        constraints = [
            models.CheckConstraint(condition=models.Q(ends_on__gte=models.F("starts_on")), name="offer_dates_in_order"),
            models.CheckConstraint(
                condition=models.Q(value__gt=0) & (
                    models.Q(kind="fixed") | models.Q(kind="percent", value__lte=100)
                ),
                name="offer_valid_discount",
            ),
        ]

    def __str__(self):
        return self.name


class ScheduleMode(models.TextChoices):
    DATE = "date", "This specific date"
    WEEKDAY = "weekday", "Every week on this day"


class MenuSchedule(TenantOwnedModel):
    """When an item is on the menu.

    Two kinds of row, and the difference is the whole design:

      mode='weekday'  a standing template — "idly every Monday breakfast"
      mode='date'     one specific day — "no idly on 2 October"

    Resolution looks for a date row first and falls back to the weekday row.
    That single rule gives three behaviours from one table: kitchens that plan
    by week, kitchens that decide each morning, and a weekly kitchen overriding
    one day without disturbing its template.

    `TenantConfig.menu_mode` only decides which editor the owner is shown. The
    resolver always consults both.
    """

    item = models.ForeignKey(MenuItem, on_delete=models.CASCADE, related_name="schedule")
    slot = models.ForeignKey(Slot, on_delete=models.CASCADE, related_name="schedule")
    mode = models.CharField(max_length=10, choices=ScheduleMode.choices)

    on_date = models.DateField(null=True, blank=True)
    weekday = models.PositiveSmallIntegerField(
        null=True, blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(6)],
        help_text="Monday=0 … Sunday=6, matching Python's date.weekday().",
    )

    available = models.BooleanField(default=True)
    qty_limit = models.PositiveIntegerField(
        null=True, blank=True, help_text="Blank means unlimited."
    )
    qty_sold = models.PositiveIntegerField(default=0)
    price_override = models.DecimalField(
        max_digits=8, decimal_places=2, null=True, blank=True
    )

    class Meta(TenantOwnedModel.Meta):
        ordering = ["slot__sort", "item__sort"]
        constraints = [
            # A row is either dated or weekly. Never both, never neither.
            models.CheckConstraint(
                condition=(
                    models.Q(mode="date", on_date__isnull=False, weekday__isnull=True)
                    | models.Q(mode="weekday", weekday__isnull=False, on_date__isnull=True)
                ),
                name="schedule_mode_matches_its_field",
            ),
            models.UniqueConstraint(
                fields=["tenant", "item", "slot", "on_date"],
                condition=models.Q(mode="date"),
                name="uniq_dated_schedule_row",
            ),
            models.UniqueConstraint(
                fields=["tenant", "item", "slot", "weekday"],
                condition=models.Q(mode="weekday"),
                name="uniq_weekly_schedule_row",
            ),
        ]

    def __str__(self):
        when = self.on_date if self.mode == ScheduleMode.DATE else f"weekday {self.weekday}"
        return f"{self.item} / {self.slot} / {when}"

    @property
    def is_sold_out(self) -> bool:
        return self.qty_limit is not None and self.qty_sold >= self.qty_limit

    @property
    def effective_price(self):
        return self.price_override if self.price_override is not None else self.item.price

    @property
    def is_on_sale(self) -> bool:
        return self.available and self.item.active and not self.is_sold_out


class MenuDay(TenantOwnedModel):
    """An explicitly saved full menu for one meal/date, including an empty menu."""
    slot = models.ForeignKey(Slot, on_delete=models.CASCADE, related_name='menu_days')
    on_date = models.DateField()
    revision = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta(TenantOwnedModel.Meta):
        constraints = [models.UniqueConstraint(fields=['tenant', 'slot', 'on_date'], name='uniq_menu_day')]


class CatalogSyncRun(TenantOwnedModel):
    """A versioned, once-only catalog correction; restarts preserve staff edits."""
    version = models.CharField(max_length=100)
    digest = models.CharField(max_length=64)
    report = models.JSONField(default=dict)
    applied_at = models.DateTimeField(auto_now_add=True)

    class Meta(TenantOwnedModel.Meta):
        constraints = [models.UniqueConstraint(fields=['tenant', 'version'], name='unique_catalog_sync_version')]


class InventoryBucket(TenantOwnedModel):
    """Optional stock: one shop bucket, or a separate bucket per meal/date."""
    item = models.ForeignKey(MenuItem, on_delete=models.PROTECT)
    bucket_key = models.CharField(max_length=120)
    slot = models.ForeignKey(Slot, null=True, blank=True, on_delete=models.PROTECT)
    on_date = models.DateField(null=True, blank=True)
    in_stock_override = models.BooleanField(null=True, default=None)
    tracked = models.BooleanField(default=False)
    remaining = models.PositiveIntegerField(default=0)
    revision = models.PositiveIntegerField(default=1)

    class Meta(TenantOwnedModel.Meta):
        constraints = [models.UniqueConstraint(fields=['tenant', 'bucket_key'], name='uniq_inventory_bucket')]


class StockReservation(TenantOwnedModel):
    order = models.ForeignKey('orders.Order', on_delete=models.PROTECT)
    reservation_key = models.CharField(max_length=120)
    bucket = models.ForeignKey(InventoryBucket, null=True, blank=True, on_delete=models.PROTECT)
    schedule = models.ForeignKey(MenuSchedule, null=True, blank=True, on_delete=models.PROTECT)
    quantity = models.PositiveIntegerField()
    released = models.BooleanField(default=False)

    class Meta(TenantOwnedModel.Meta):
        constraints = [models.UniqueConstraint(fields=['tenant', 'order', 'reservation_key'], name='uniq_order_stock_reservation')]
