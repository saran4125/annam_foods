"""Forms the kitchen owner edits their store with.

Every queryset is re-read inside __init__, i.e. inside the request's tenant
context, so a dropdown can only ever offer this kitchen's own rows.
"""
import re

from django import forms
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.utils.text import capfirst, slugify

from apps.catalog.models import MenuCategory, MenuItem, MenuSchedule, ScheduleMode, Slot, WebsiteOffer
from apps.content.models import Banner, Page
from apps.content.services import safe_link
from apps.delivery.models import DeliveryZone

MAX_IMAGE_BYTES = 5 * 1024 * 1024
WEEKDAYS = [(0, "Mon"), (1, "Tue"), (2, "Wed"), (3, "Thu"), (4, "Fri"), (5, "Sat"), (6, "Sun")]


def _check_image(image):
    if image and hasattr(image, "size") and image.size > MAX_IMAGE_BYTES:
        raise ValidationError("Images must be 5 MB or smaller.")
    return image


def scoped_formfield(db_field, **kwargs):
    """Build foreign-key fields without touching the tenant-scoped manager.

    Django builds a ModelForm's FK querysets when the form *class* is created,
    at import time, where there is no tenant -- and our managers fail closed.
    FK fields start empty here; each form's __init__ sets the real queryset
    inside the request's tenant context."""
    if isinstance(db_field, models.ForeignKey):
        options = {"label": capfirst(db_field.verbose_name), "help_text": db_field.help_text}
        options.update({k: v for k, v in kwargs.items() if k in ("label", "help_text", "widget")})
        return forms.ModelChoiceField(
            queryset=db_field.remote_field.model.all_tenants.none(),
            required=not db_field.blank, **options,
        )
    return db_field.formfield(**kwargs)


class BaseMeta:
    formfield_callback = scoped_formfield


class StyledForm(forms.ModelForm):
    """Adds the owner-theme classes so templates can render fields generically."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, (forms.CheckboxInput, forms.CheckboxSelectMultiple)):
                continue
            widget.attrs.setdefault("class", "o-input")


class DishForm(StyledForm):
    featured = forms.BooleanField(required=False, help_text="Show in “Popular in the shop” on the home page.")
    membership_editor = forms.CharField(initial='1',required=False,widget=forms.HiddenInput)
    meals = forms.MultipleChoiceField(choices=[('breakfast','Breakfast'),('lunch','Lunch'),('dinner','Dinner')], required=False, widget=forms.CheckboxSelectMultiple, help_text='Choose every meal this dish belongs to. Select daily availability separately.')
    slot = forms.ModelChoiceField(queryset=Slot.all_tenants.none(), required=False,  # real queryset set per request
                                  help_text="Daily meals only: which meal this dish is served at.")
    weekdays = forms.TypedMultipleChoiceField(
        choices=WEEKDAYS, coerce=int, required=False, widget=forms.CheckboxSelectMultiple,
        help_text="Daily meals only: the days it is on the menu every week.",
    )

    class Meta(BaseMeta):
        model = MenuItem
        fields = ["name", "category", "fulfilment", "price", "description", "image", "in_stock",
                  "is_veg", "active", "sort"]
        labels = {"fulfilment": "Type", "is_veg": "Vegetarian", "active": "On sale",
                  "sort": "Display order"}
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}
        help_texts = {"fulfilment": "Daily meal = cooked for a slot. Shop item = packed and shipped.",
                      "active": "Untick to hide it from the website (sold out, seasonal…).",
                      "sort": "Lower numbers appear first in menus and the shop. Choose a position from 1. Other dishes shift automatically within this category, meal or Shop list. Home favourites remain grouped separately."}

    def __init__(self, *args, menu_slot=None, menu_date=None, display_category=None, **kwargs):
        self.legacy_schedule = bool(args and args[0] is not None and ('slot' in args[0] or 'weekdays' in args[0]) and args[0].get('membership_editor') != '1')
        self.menu_slot = menu_slot
        self.menu_date = menu_date
        super().__init__(*args, **kwargs)
        self.original_in_stock = self.instance.in_stock
        self.original_sort = self.instance.sort if self.instance.pk else None
        from apps.catalog.display_order import position
        from apps.catalog.library import meal_keys
        keys = ["shop"] if self.instance.fulfilment == "courier" else (meal_keys(self.instance) if self.instance.pk else [])
        self.display_group = ("category:" + str(display_category.pk)) if display_category and display_category.slug not in ("breakfast", "lunch", "dinner", "shop") else (menu_slot.key if menu_slot else (keys[0] if keys else None))
        if self.instance.pk and self.display_group:
            self.initial["sort"] = max(1,position(self.instance,self.display_group))
        self.fields["sort"].widget.attrs["min"] = 1
        if not self.instance.pk:self.initial["sort"] = 1
        self.fields["fulfilment"].choices = [("scheduled", "Daily meal"), ("courier", "Shop item")]
        self.fields["category"].queryset = MenuCategory.objects.filter(
            models.Q(active=True) | models.Q(pk=self.instance.category_id)
        )
        self.fields["slot"].queryset = Slot.objects.all()
        self.fields["slot"].widget.attrs["class"] = "o-input"
        if self.instance.pk:
            self.fields["featured"].initial = "featured" in (self.instance.tags or [])
            rows = MenuSchedule.objects.filter(item=self.instance, mode=ScheduleMode.WEEKDAY)
            first = rows.filter(slot=menu_slot).first() if menu_slot else rows.first()
            if first:
                self.fields["slot"].initial = first.slot_id
                self.fields["weekdays"].initial = sorted(
                    rows.filter(slot=first.slot).values_list("weekday", flat=True))
        else:
            self.fields["weekdays"].initial = [0, 1, 2, 3, 4, 5, 6]
            if menu_slot:
                self.fields["slot"].initial = menu_slot.pk

        from apps.catalog.library import meal_keys
        self.fields['meals'].initial = meal_keys(self.instance) if self.instance.pk else ([menu_slot.key] if menu_slot else [])
        self.fields['slot'].widget = forms.HiddenInput()
        self.fields['weekdays'].widget = forms.MultipleHiddenInput()

        if self.instance.fulfilment=="scheduled" and not menu_date:
            self.fields["in_stock"].disabled=True
            self.fields["in_stock"].help_text="Choose a meal and date in Dishes & products to change its stock."
        if menu_date:
            from django.utils import timezone
            if menu_date < timezone.localdate():self.fields["in_stock"].disabled=True
            from apps.catalog.inventory import state
            stock=state(self.instance,menu_date,menu_slot) if self.instance.pk and menu_slot else None
            if stock and stock.in_stock_override is not None:self.initial["in_stock"]=stock.in_stock_override
            from apps.catalog.models import MenuDay
            plan = MenuDay.objects.filter(slot=menu_slot, on_date=menu_date).first() if menu_slot else None
            self.fields['day_revision'] = forms.IntegerField(min_value=0, initial=plan.revision if plan else 0, widget=forms.HiddenInput)
            self.fields['weekdays'].disabled = True
            self.fields['weekdays'].initial = []
            if menu_slot:
                self.fields['slot'].initial = menu_slot.pk
            initial_available = True
            if self.instance.pk and menu_slot:
                from apps.catalog.services import resolve_menu
                entry = next((e for e in resolve_menu(menu_date, menu_slot, include_unavailable=True, include_inactive=True)
                              if e.item.pk == self.instance.pk), None)
                initial_available = entry.available if entry else False
            self.fields['day_available'] = forms.BooleanField(required=False, initial=initial_available,
                label='Available on ' + menu_date.strftime('%A, %d %B %Y'),
                help_text='Changes this date only. Other dates and recurring schedules stay unchanged.')
            from apps.catalog.services import meal_carries_forward
            if menu_slot and meal_carries_forward(menu_slot):
                self.fields['day_available'].help_text = 'Changes this meal and following dates without their own saved menu.'

    def clean_image(self):
        return _check_image(self.cleaned_data.get("image"))

    def clean(self):
        data = super().clean()
        if data.get("fulfilment") == "scheduled" and (data.get("weekdays") or self.menu_date) and not data.get("slot") and self.menu_date:
            self.add_error("slot", "Choose the meal this dish is served at.")
        return data

    @transaction.atomic
    def save(self, commit=True):
        from apps.catalog.display_order import lock_store
        lock_store()
        item = super().save(commit=False)
        keys = self.cleaned_data.get('meals') or ([self.cleaned_data['slot'].key] if self.legacy_schedule and self.cleaned_data.get('slot') else [])
        if not self.legacy_schedule and not keys and item.fulfilment == 'scheduled' and item.category_id:
            from apps.catalog.library import MEALS
            keys = [item.category.slug] if item.category.slug in MEALS else []
        tags = [t for t in (item.tags or []) if t != 'featured' and t != 'meals:assigned' and not t.startswith('meal:')]
        if item.fulfilment == 'scheduled':
            tags += ['meals:assigned'] + ['meal:' + key for key in keys]
        if self.cleaned_data.get("featured"):
            tags.append("featured")
        item.tags = tags
        if self.menu_date and item.fulfilment=="scheduled":item.in_stock=self.original_in_stock
        item.save()
        self._sync_schedule(item)
        if self.menu_date and self.menu_slot and item.fulfilment=="scheduled" and not self.fields["in_stock"].disabled:
            from apps.catalog.inventory import set_meal_stock
            set_meal_stock(item,on_date=self.menu_date,slot=self.menu_slot,in_stock=self.cleaned_data["in_stock"])
        from apps.catalog.display_order import move
        move(item,self.cleaned_data["sort"],group=self.display_group,previous_sort=self.original_sort)
        return item

    def _sync_schedule(self, item):
        """Weekly menu rows follow the form; dated overrides are left alone."""
        slot = self.cleaned_data.get("slot")
        if self.menu_date and item.fulfilment == 'scheduled':
            from apps.catalog.daily_menus import set_daily_availability
            set_daily_availability(slot=slot, on_date=self.menu_date, item=item,
                                   available=self.cleaned_data.get('day_available', False), revision=self.cleaned_data['day_revision'])
            return
        if not self.legacy_schedule:
            return
        weekly = MenuSchedule.objects.filter(item=item, mode=ScheduleMode.WEEKDAY)
        days = set(self.cleaned_data.get("weekdays") or [])
        if item.fulfilment != "scheduled":
            weekly.delete()
            return
        if self.menu_slot:
            # Only the meal being edited may change; preserve other meal rows.
            weekly = weekly.filter(slot=self.menu_slot)
        if not slot:
            weekly.delete()
            return
        weekly.exclude(slot=slot).delete()
        weekly = MenuSchedule.objects.filter(item=item, mode=ScheduleMode.WEEKDAY)
        weekly.filter(slot=slot).exclude(weekday__in=days).delete()
        have = set(weekly.filter(slot=slot).values_list("weekday", flat=True))
        for day in sorted(days - have):
            MenuSchedule.objects.create(item=item, slot=slot, mode=ScheduleMode.WEEKDAY, weekday=day)


class CategoryForm(StyledForm):
    subcategories = forms.ModelMultipleChoiceField(queryset=MenuCategory.all_tenants.none(), required=False,
        widget=forms.CheckboxSelectMultiple, label="Related categories", help_text="Select existing categories to display above these products.")
    class Meta(BaseMeta):
        model = MenuCategory
        fields = ["name", "slug", "description", "subcategories", "sort", "active", "order_separately"]
        labels = {"sort": "Display order", "active": "Visible", "order_separately": "Order separately"}
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}
        help_texts = {"slug": "The web address, e.g. /shop/podi/. Leave blank to make one from the name.", "sort":"Lower numbers show this category earlier."}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["slug"].required = False
        self.fields["subcategories"].queryset = MenuCategory.objects.exclude(pk=self.instance.pk).order_by("sort", "name", "pk")
        if self.instance.pk:
            self.initial["subcategories"] = list(MenuCategory.objects.filter(parent=self.instance).values_list("pk", flat=True))

    @transaction.atomic
    def save(self, commit=True):
        from apps.catalog.display_order import lock_store
        from apps.catalog.category_tree import set_subcategories
        lock_store()
        category = super().save(commit=commit)
        if commit:
            set_subcategories(category, list(self.cleaned_data["subcategories"]))
        return category

    def clean_image(self):
        return _check_image(self.cleaned_data.get("image"))

    def clean_slug(self):
        slug = slugify(self.cleaned_data.get("slug") or self.cleaned_data.get("name") or "")[:80]
        if not slug:
            slug = slugify(self.data.get("name", ""))[:80]
        clash = MenuCategory.objects.filter(slug=slug)
        if self.instance.pk:
            clash = clash.exclude(pk=self.instance.pk)
        if slug and clash.exists():
            raise ValidationError("Another category already uses this web address.")
        return slug



class SlotForm(StyledForm):
    def clean(self):
        data=super().clean()
        if data.get('key') in ('snack','snacks'): self.add_error('key','Snacks are shop products, not a meal time.')
        if data.get('order_days_before')==0 and data.get('order_opens_at') and data.get('order_cutoff') and data['order_opens_at']>=data['order_cutoff']:
            self.add_error('order_opens_at','Same-day opening must be before the closing time.')
        return data

    class Meta(BaseMeta):
        model = Slot
        fields = ["label", "key", "order_opens_at", "order_days_before", "order_cutoff", "delivery_from", "delivery_to", "sort", "active"]
        labels = {"label": "Meal name", "key": "Short code", "order_cutoff": "Orders close at",
                  "sort": "Display order"}
        widgets = {f: forms.TimeInput(attrs={"type": "time"}, format="%H:%M")
                   for f in ("order_opens_at", "order_cutoff", "delivery_from", "delivery_to")}
        help_texts = {"key": "Lowercase, no spaces, e.g. breakfast.",
                      "order_cutoff": "India time on the delivery date. Opening time and days before delivery control advance orders."}


class WebsiteOfferForm(StyledForm):
    products = forms.ModelMultipleChoiceField(
        queryset=MenuItem.all_tenants.none(), required=False,
        help_text="Select the individual dishes or products to include.",
    )
    categories = forms.ModelMultipleChoiceField(
        queryset=MenuCategory.all_tenants.none(), required=False,
        help_text="Select one or more categories to include their eligible products.",
    )

    class Meta(BaseMeta):
        model = WebsiteOffer
        fields = ["name", "kind", "value", "starts_on", "ends_on", "products", "categories", "active"]
        widgets = {
            "starts_on": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
            "ends_on": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["products"].queryset = MenuItem.objects.order_by("name", "pk")
        self.fields["categories"].queryset = MenuCategory.objects.order_by("name", "pk")

    def clean(self):
        data = super().clean()
        if not data.get("products") and not data.get("categories"):
            raise ValidationError("Choose at least one product or category.")
        return data

    @transaction.atomic
    def save(self, commit=True):
        return super().save(commit=commit)


class BannerForm(StyledForm):
    class Meta(BaseMeta):
        model = Banner
        fields = ["title", "subtitle", "image", "link", "sort", "active"]
        labels = {"sort": "Display order", "active": "Showing"}
        help_texts = {"image": "Wide artwork, about 1920 × 680. The first three showing banners rotate in the offers slider.",
                      "link": "Where a tap goes, e.g. /shop/sweets/ or /menu/."}

    def clean_image(self):
        return _check_image(self.cleaned_data.get("image"))

    def clean_link(self):
        link = (self.cleaned_data.get("link") or "").strip()
        if link and not safe_link(link):
            raise ValidationError("Use a page on this site (starting with /) or an https:// link.")
        return link


class PageForm(StyledForm):
    class Meta(BaseMeta):
        model = Page
        fields = ["title", "slug", "body_md", "seo_description", "published", "show_in_nav", "sort"]
        labels = {"body_md": "Content", "seo_description": "Search description",
                  "show_in_nav": "Show in top menu", "sort": "Display order"}
        widgets = {"body_md": forms.Textarea(attrs={"rows": 12})}
        help_texts = {"body_md": "Write normally. **bold**, - lists and [links](/shop/) work."}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["slug"].required = False

    def clean_slug(self):
        slug = slugify(self.cleaned_data.get("slug") or self.data.get("title", ""))[:80]
        clash = Page.objects.filter(slug=slug)
        if self.instance.pk:
            clash = clash.exclude(pk=self.instance.pk)
        if clash.exists():
            raise ValidationError("Another page already uses this web address.")
        return slug


class ZoneForm(StyledForm):
    slot_keys = forms.MultipleChoiceField(required=False, widget=forms.CheckboxSelectMultiple,
                                          label="Meals delivered here",
                                          help_text="Leave all unticked to deliver every meal here.")

    class Meta(BaseMeta):
        model = DeliveryZone
        fields = ["pincode", "area_name", "delivery_fee", "min_order", "slot_keys", "active"]
        labels = {"min_order": "Minimum order", "active": "Delivering"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        choices = [(s.key, s.label) for s in Slot.objects.exclude(key__in=['snack','snacks'])]
        choices.append(('snacks','Shop products'))
        known = {key for key, _ in choices}
        # Keep imported delivery types (e.g. snacks) editable even before their
        # menu slot is configured. Do not silently discard them on a zone edit.
        choices.extend((key, key.replace('_', ' ').title()) for key in (self.instance.slot_keys or []) if key not in known and key not in ('snack','snacks'))
        self.fields["slot_keys"].choices = choices

    def clean_pincode(self):
        pincode = re.sub(r"\D", "", self.cleaned_data.get("pincode", ""))
        if len(pincode) != 6:
            raise ValidationError("Enter a 6-digit pincode.")
        return pincode


class ZonePincodeForm(forms.Form):
    pincode = forms.RegexField(r"^[1-9][0-9]{5}$", max_length=6,
        error_messages={"invalid": "Enter a 6-digit pincode."},
        widget=forms.TextInput(attrs={"class": "o-input", "inputmode": "numeric"}))


class ZoneAreaForm(ZoneForm):
    class Meta(ZoneForm.Meta):
        fields = ["area_name", "delivery_fee", "min_order", "slot_keys", "active"]

    def clean_delivery_fee(self):
        value = self.cleaned_data["delivery_fee"]
        if value < 0:
            raise ValidationError("Delivery charge cannot be negative.")
        return value

    def clean_min_order(self):
        value = self.cleaned_data["min_order"]
        if value < 0:
            raise ValidationError("Minimum order cannot be negative.")
        return value


ZoneAreas = forms.modelformset_factory(DeliveryZone, form=ZoneAreaForm,
    extra=0, min_num=1, validate_min=True, max_num=100, validate_max=True)


class SettingsForm(forms.Form):
    """Store identity and the home page hero. Stored on TenantConfig."""

    brand_name = forms.CharField(max_length=120, label="Store name")
    tagline = forms.CharField(max_length=200, required=False)
    support_phone = forms.CharField(max_length=20, required=False, label="Phone / WhatsApp")
    contact_email = forms.EmailField(required=False, label="Email")
    brand_color = forms.CharField(max_length=7, label="Brand colour",
                                  widget=forms.TextInput(attrs={"type": "color"}))
    logo = forms.ImageField(required=False, help_text="PNG or JPG, 5 MB max.")
    announcements = forms.CharField(required=False, widget=forms.Textarea(attrs={"rows": 4}),
                                    help_text="One message per line. They scroll in the strip at the top.")
    hero_kicker = forms.CharField(max_length=80, required=False, label="Hero: small heading")
    hero_title = forms.CharField(max_length=120, required=False, label="Hero: headline")
    hero_body = forms.CharField(max_length=300, required=False, label="Hero: text",
                                widget=forms.Textarea(attrs={"rows": 3}))
    website_ordering = forms.BooleanField(required=False, label="Take orders on the website")
    snacks_courier = forms.BooleanField(required=False, label="Run the shop (shipped goods)")
    carry_forward_meals = forms.BooleanField(required=False,
        label="Repeat saved breakfast, lunch and dinner on following days",
        help_text="Each meal repeats its latest saved menu until changed. Already saved dates keep their own menu.")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if not isinstance(field.widget, forms.CheckboxInput) and name != "brand_color":
                field.widget.attrs.setdefault("class", "o-input")

    def clean_brand_color(self):
        value = self.cleaned_data["brand_color"]
        if not re.fullmatch(r"#[0-9A-Fa-f]{6}", value or ""):
            raise ValidationError("Pick a colour.")
        return value

    def clean_logo(self):
        return _check_image(self.cleaned_data.get("logo"))


class BillingSettingsForm(StyledForm):
    next_invoice_number = forms.IntegerField(required=False, min_value=1, max_value=2147483646,
        label="Starting / next invoice number")
    numbering_year = forms.CharField(required=False, widget=forms.HiddenInput)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from apps.billing.services import financial_year, next_invoice_number
        fy, number = financial_year(), next_invoice_number()
        self.fields['numbering_year'].initial = fy
        self.fields['next_invoice_number'].widget.attrs['placeholder'] = str(number)
        preview = self.instance.number_format.format(prefix=self.instance.invoice_prefix, fy=fy, seq=number)
        self.fields['next_invoice_number'].help_text = f"Next invoice: {preview}. Enter the number to start from for financial year {fy}. Leave blank to keep the current sequence. Existing invoices stay unchanged."

    def save(self, commit=True):
        profile = super().save(commit=False)
        if not commit:
            return profile
        from apps.billing.services import save_billing_settings
        profile.bill_timing = 'on_payment'
        return save_billing_settings(profile, next_number=self.cleaned_data.get('next_invoice_number'),
                                     numbering_year=self.cleaned_data.get('numbering_year'))

    class Meta:
        from apps.tenancy.models import BillingProfile
        model = BillingProfile
        fields = ["legal_name", "address", "state", "state_code", "fssai_no", "invoice_prefix", "next_invoice_number",
                  "gst_mode", "gstin", "tax_rate", "sac", "prices_include_tax", "round_total",
                  "delivery_fee_taxable", "footer"]
        widgets = {"address": forms.Textarea(attrs={"rows": 3}), "footer": forms.Textarea(attrs={"rows": 2})}
        labels = {"fssai_no": "FSSAI number", "gstin": "GSTIN", "sac": "SAC / HSN code"}

    def clean(self):
        from apps.billing.services import validate_billing_profile
        data = super().clean()
        if self.errors:
            return data
        from copy import copy
        profile = copy(self.instance)
        for field, value in data.items():
            setattr(profile, field, value)
        profile.bill_timing = "on_payment"
        try:
            validate_billing_profile(profile)
        except (ValueError, ValidationError) as exc:
            raise ValidationError(" ".join(exc.messages) if isinstance(exc, ValidationError) else str(exc)) from exc
        return data


class CheckoutSettingsForm(forms.Form):
    courier_online_enabled = forms.BooleanField(required=False,label="Enable online courier-charge payments",help_text="Keep off until Razorpay and separate courier payments are tested. Manual collection remains available.")
    courier_notifications_enabled = forms.BooleanField(required=False, label='Enable automatic courier WhatsApp notifications', help_text='Leave off while WhatsApp is offline. Drafts remain held for manual communication.')
    courier_customer_template = forms.SlugField(required=False,max_length=100,label="Approved customer courier WhatsApp template",help_text="Two body parameters: order reference and notice text. Required before automatic messaging is enabled.")
    courier_team_template = forms.SlugField(required=False,max_length=100,label="Approved team courier WhatsApp template",help_text="Two body parameters: order reference and notice text.")
    courier_template_language = forms.CharField(required=False,max_length=20,initial="en",label="Template language code")
    courier_team_phone = forms.CharField(required=False,max_length=20,label='Team WhatsApp phone (international format)',help_text='If blank, the store support number is used.')
    courier_enabled = forms.BooleanField(required=False, label='Enable courier delivery for shop orders')
    courier_fee = forms.DecimalField(min_value=0, max_value=99999, decimal_places=2, label='Legacy courier charge (unused for post-dispatch courier orders)')
    courier_minimum = forms.DecimalField(min_value=0, max_value=99999, decimal_places=2, label='Minimum shop items subtotal (₹)')
    payment_instructions = forms.CharField(required=False, max_length=1000, label='Manual payment instructions',
        help_text='Shown after placing an order. Payment stays pending until staff confirms receipt.', widget=forms.Textarea(attrs={'rows': 4}))
    closed_dates = forms.CharField(required=False, max_length=4026, label='Closed meal dates',
        help_text='YYYY-MM-DD, one date per line. Meals cannot be ordered for these dates.', widget=forms.Textarea(attrs={'rows': 3}))

    def __init__(self, *args, config, **kwargs):
        settings = config.checkout_settings or {}
        initial = {**settings, 'closed_dates': '\n'.join(settings.get('closed_dates', [])),
                   'courier_fee': settings.get('courier_fee', '0'), 'courier_minimum': settings.get('courier_minimum', '0')}
        super().__init__(*args, initial=initial, **kwargs)
        for field in self.fields.values():
            if not isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs['class'] = 'o-input'

    def clean_courier_team_phone(self):
        import re
        phone=re.sub(r'[ ()+-]','',self.cleaned_data.get('courier_team_phone',''))
        if phone and not re.fullmatch(r'[1-9][0-9]{6,14}',phone):
            raise ValidationError('Enter an international phone number with country code.')
        return phone

    def clean(self):
        from apps.delivery.checkout import validate_checkout_settings
        data = super().clean()
        if self.errors:
            return data
        settings = {key: data[key] for key in ('courier_enabled', 'payment_instructions','courier_online_enabled','courier_notifications_enabled','courier_team_phone','courier_customer_template','courier_team_template','courier_template_language')}
        settings.update(courier_fee=str(data['courier_fee']), courier_minimum=str(data['courier_minimum']),
            closed_dates=sorted(set(data['closed_dates'].split())))
        if data.get('courier_notifications_enabled') and (not data.get('courier_customer_template') or not data.get('courier_team_template')):
            raise ValidationError('Configure both approved courier WhatsApp templates before enabling automatic notifications.')
        data['settings'] = validate_checkout_settings(settings)
        return data


class DailyMenuForm(forms.Form):
    items = forms.ModelMultipleChoiceField(queryset=MenuItem.all_tenants.none(), required=False,
        widget=forms.CheckboxSelectMultiple, label='Dishes for this menu')
    revision = forms.IntegerField(min_value=0, widget=forms.HiddenInput)

    def __init__(self, *args, selected, revision=0, **kwargs):
        super().__init__(*args, initial={'items': selected, 'revision': revision}, **kwargs)
        self.fields['items'].queryset = MenuItem.objects.filter(fulfilment='scheduled').order_by('-active', 'name')
