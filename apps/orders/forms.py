from django import forms
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.core.models import City, PickupPoint, Zone
from apps.core.phone import normalize_bd_phone
from apps.core.routing import vendor_for
from apps.scheduling.models import DeliverySlot

from .basket import MAX_QUANTITY
from .models import Review


class AddForm(forms.Form):
    variant = forms.IntegerField()
    quantity = forms.IntegerField(min_value=1, max_value=MAX_QUANTITY)
    message = forms.CharField(max_length=40, required=False)
    design = forms.IntegerField(required=False)
    photo = forms.FileField(required=False)


class QuantityForm(forms.Form):
    quantity = forms.IntegerField(min_value=0, max_value=MAX_QUANTITY)


def _open_places(model):
    return (
        model.objects.filter(is_active=True, city__is_active=True)
        .select_related("city", "hub")
        .order_by("city__name", "name")
    )


class PlaceForm(forms.Form):
    """Where and when. Enough to show slots and a total."""

    place = forms.ChoiceField(
        label=_("Area or collection point"),
        error_messages={
            "required": _("Choose an area."),
            "invalid_choice": _("We do not deliver there yet. Choose another area."),
        },
    )
    date = forms.DateField(
        label=_("Which day?"),
        widget=forms.DateInput({"type": "date"}, format="%Y-%m-%d"),
        error_messages={"required": _("Choose a day."), "invalid": _("Choose a day.")},
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.places = {}
        groups = {}
        for prefix, model in (("zone", Zone), ("pickup", PickupPoint)):
            for place in _open_places(model):
                if vendor_for(place) is None:
                    continue
                value = f"{prefix}:{place.pk}"
                self.places[value] = place
                if prefix == "zone":
                    group = _("Deliver in %(city)s") % {"city": place.city.name}
                    label = f"{place.name} (+৳{place.delivery_fee:.0f})"
                else:
                    group = _("Collect in %(city)s") % {"city": place.city.name}
                    label = place.name
                groups.setdefault((place.city_id, group), []).append((value, label))
        # For narrowing the list by division and district (see partials/_place.html).
        self.place_groups = [
            {"district": district, "label": label, "places": places}
            for (district, label), places in groups.items()
        ]
        self.fields["place"].choices = [
            ("", _("Choose an area")),
            *((group["label"], group["places"]) for group in self.place_groups),
        ]

    def divisions(self) -> list[dict]:
        """Every division and its districts, and which of them can be ordered to."""
        served = {group["district"] for group in self.place_groups}
        result = []
        cities = list(City.objects.all())
        for value, label in City.Division.choices:
            districts = [
                {"id": city.pk, "name": city.name, "is_open": city.pk in served}
                for city in cities
                if city.division == value
            ]
            is_open = any(district["is_open"] for district in districts)
            result.append(
                {"value": value, "name": label, "is_open": is_open, "districts": districts}
            )
        return result

    def clean_place(self):
        return self.places[self.cleaned_data["place"]]


class CheckoutForm(PlaceForm):
    slot = forms.ModelChoiceField(
        DeliverySlot.objects.filter(is_active=True),
        error_messages={"required": _("Choose a time."), "invalid_choice": _("Choose a time.")},
    )
    name = forms.CharField(
        label=_("Your name"),
        max_length=100,
        widget=forms.TextInput({"autocomplete": "name"}),
        error_messages={"required": _("Enter your name.")},
    )
    phone = forms.CharField(
        label=_("Mobile number"),
        widget=forms.TextInput(
            {"type": "tel", "autocomplete": "tel", "placeholder": "01712 345678"}
        ),
        error_messages={"required": _("Enter your mobile number.")},
    )
    address = forms.CharField(
        label=_("Delivery address"),
        max_length=300,
        required=False,
        widget=forms.Textarea({"rows": 2, "autocomplete": "street-address"}),
    )
    note = forms.CharField(
        label=_("Anything we should know? (optional)"), max_length=300, required=False
    )
    remind = forms.BooleanField(required=False)
    code = forms.CharField(max_length=10, required=False)
    expected_total = forms.DecimalField(
        error_messages={"required": _("Choose a time."), "invalid": _("Choose a time.")}
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["date"].widget.attrs["min"] = timezone.localdate().isoformat()

    def clean_phone(self):
        return normalize_bd_phone(self.cleaned_data["phone"])

    def clean(self):
        data = super().clean()
        if isinstance(data.get("place"), Zone) and not data.get("address"):
            self.add_error("address", _("Enter the address to deliver to."))
        return data


class FindForm(forms.Form):
    phone = forms.CharField(
        label=_("Mobile number"),
        widget=forms.TextInput(
            {"type": "tel", "autocomplete": "tel", "placeholder": "01712 345678", "class": "field"}
        ),
        error_messages={"required": _("Enter your mobile number.")},
    )
    number = forms.RegexField(
        # Any digits, so Bangla ones work too.
        r"(?i)^\s*(?:PS-?)?\s*(\d{1,9})\s*$",
        label=_("Order number"),
        widget=forms.TextInput({"placeholder": "PS-00012", "class": "field"}),
        error_messages={
            "required": _("Enter your order number."),
            "invalid": _("An order number looks like PS-00012."),
        },
    )

    def clean_phone(self):
        return normalize_bd_phone(self.cleaned_data["phone"])

    def clean_number(self):
        return int("".join(c for c in self.cleaned_data["number"] if c.isdecimal()))


class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ["rating", "text"]
