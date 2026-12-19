"""Staff order capture; prices always come from the kitchen catalog."""
import re
from django import forms
from django.forms import formset_factory
from apps.catalog.models import MenuItem
from apps.delivery.models import DeliveryZone


class AreaField(forms.ModelChoiceField):
    def label_from_instance(self,obj):
        return f'{obj.area_name} — {obj.pincode} — ₹{obj.delivery_fee:.2f}'

    def clean(self, value):
        if value in ('collection', 'courier'):
            return None
        return super().clean(value)


class ManualOrderForm(forms.Form):
    token = forms.CharField(widget=forms.HiddenInput)
    discount = forms.DecimalField(
        label="Order discount (₹)", min_value=0, max_digits=8, decimal_places=2, required=False,
        help_text="Optional fixed discount on the items subtotal.",
    )
    channel = forms.ChoiceField(choices=[("manual", "Manual / phone / walk-in"), ("whatsapp", "WhatsApp booking entered by staff")])
    name = forms.CharField(max_length=120, label="Customer name")
    phone = forms.CharField(max_length=20, label="Customer phone")
    address = forms.CharField(required=False, widget=forms.Textarea(attrs={"rows": 2}))
    delivery_date = forms.DateField(required=True,label='Delivery date',widget=forms.DateInput(attrs={'type':'date','class':'o-input'}))
    fulfilment_method = forms.CharField(required=False,widget=forms.HiddenInput)
    city = forms.CharField(required=False,max_length=80)
    state = forms.CharField(required=False,max_length=100,initial='Tamil Nadu')
    country = forms.CharField(required=False,max_length=80,initial='India')
    postal_code = forms.CharField(required=False,max_length=20)
    zone = AreaField(queryset=DeliveryZone.all_tenants.none(), required=True,
        help_text="Choose a delivery area or explicitly choose collection. Pincode and delivery fee come from the area.")
    payment_mode = forms.ChoiceField(choices=[("manual", "UPI / cash / other payment recorded by staff"), ("cod", "Payment not received — collect on delivery")])

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["zone"].queryset = DeliveryZone.objects.filter(active=True)
        self.fields["zone"].choices = [("", "Select delivery area"), ("collection", "Collection / takeaway"),
            ("courier", "Courier outside Chennai — charge after dispatch"),
            *[(z.pk, self.fields["zone"].label_from_instance(z)) for z in self.fields["zone"].queryset]]
        self.fields["zone"].label = "Delivery area"
        self.fields["channel"].label = "Order source"
        self.fields["payment_mode"].choices = [("manual", "Cash / UPI / bank transfer"), ("cod", "Payment not received — collect on delivery")]
        self.fields["name"].widget.attrs.update(placeholder="Customer's full name", autocomplete="name")
        self.fields["phone"].widget.attrs.update(placeholder="Phone number", autocomplete="tel", inputmode="tel")
        self.fields["address"].widget.attrs.update(placeholder="Door number, street and landmark", autocomplete="street-address")
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "o-input")

    def clean_phone(self):
        phone = re.sub(r"[\s()+-]", "", self.cleaned_data["phone"])
        if not re.fullmatch(r"[0-9]{10,15}", phone):
            raise forms.ValidationError("Enter a phone number with 10 to 15 digits.")
        return phone

    def clean(self):
        data = super().clean()
        selection = self.data.get("zone", "")
        data["fulfilment_method"] = selection if selection in ("collection", "courier") else "local"
        if data.get("zone"):
            data["postal_code"] = data["zone"].pincode
        if data.get("zone") and not data.get("address"):
            self.add_error("address", "Enter a delivery address for this delivery area.")
        return data


class PricedItemField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return f"{obj.name} — ₹{obj.price:.2f}"


class OrderLineForm(forms.Form):
    meal = forms.ChoiceField(required=False, widget=forms.HiddenInput, label='Food category',choices=[('','Choose food category'),('breakfast','Breakfast'),('lunch','Lunch'),('dinner','Dinner'),('snacks','Snacks')])
    item = PricedItemField(queryset=MenuItem.all_tenants.none())
    quantity = forms.IntegerField(min_value=1, max_value=999, initial=1)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["item"].queryset = MenuItem.objects.filter(active=True,in_stock=True).order_by("name")
        for field in self.fields.values():
            field.widget.attrs["class"] = "o-input"


OrderLines = formset_factory(OrderLineForm, extra=0, min_num=1, validate_min=True,
                            max_num=50, validate_max=True, absolute_max=50, can_delete=True)
