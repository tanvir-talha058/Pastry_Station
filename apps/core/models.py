from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.core.serializers.json import DjangoJSONEncoder
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from .phone import normalize_bd_phone


class TimeStampedModel(models.Model):
    is_active = models.BooleanField(_("active"), default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


def validate_phone(value):
    normalize_bd_phone(value)


class City(TimeStampedModel):
    """A district. Customers can choose it once it is active and has a place to serve."""

    class Division(models.TextChoices):
        BARISHAL = "barishal", _("Barishal")
        CHATTOGRAM = "chattogram", _("Chattogram")
        DHAKA = "dhaka", _("Dhaka")
        KHULNA = "khulna", _("Khulna")
        MYMENSINGH = "mymensingh", _("Mymensingh")
        RAJSHAHI = "rajshahi", _("Rajshahi")
        RANGPUR = "rangpur", _("Rangpur")
        SYLHET = "sylhet", _("Sylhet")

    division = models.CharField(_("division"), max_length=20, choices=Division.choices)
    name = models.CharField(_("name"), max_length=100)
    slug = models.SlugField(unique=True)

    class Meta:
        ordering = ["name"]
        verbose_name = _("district")
        verbose_name_plural = _("districts")

    def __str__(self):
        return self.name


class Located(models.Model):
    """Something with a point on the map, used to find the nearest vendor."""

    latitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        validators=[MinValueValidator(-90), MaxValueValidator(90)],
        help_text="From Google Maps: right-click the spot and copy the first number.",
    )
    longitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        validators=[MinValueValidator(-180), MaxValueValidator(180)],
        help_text="The second number.",
    )

    class Meta:
        abstract = True

    @property
    def has_coordinates(self):
        return self.latitude is not None and self.longitude is not None

    def clean(self):
        super().clean()
        if (self.latitude is None) != (self.longitude is None):
            raise ValidationError(_("Enter both the latitude and the longitude, or neither."))


class Hub(Located, TimeStampedModel):
    """A vendor: it makes the orders for the locations nearest to it."""

    city = models.ForeignKey(
        City, on_delete=models.PROTECT, related_name="hubs", verbose_name=_("district")
    )
    name = models.CharField(_("name"), max_length=100)
    slug = models.SlugField(unique=True)
    address = models.TextField(_("address"), blank=True)
    phone = models.CharField(
        _("mobile number"),
        max_length=20,
        blank=True,
        validators=[validate_phone],
        help_text="Gets an SMS for every new order.",
    )

    class Meta:
        ordering = ["name"]
        verbose_name = _("vendor")

    def __str__(self):
        return self.name

    def clean(self):
        super().clean()
        if self.pk and (
            self.zones.exclude(city_id=self.city_id).exists()
            or self.pickup_points.exclude(city_id=self.city_id).exists()
        ):
            raise ValidationError(
                {"city": _("This vendor still serves zones or pickup points in another city.")}
            )


class HubServedLocation(TimeStampedModel):
    """A place customers choose."""

    city = models.ForeignKey(
        City, on_delete=models.PROTECT, related_name="%(class)ss", verbose_name=_("district")
    )
    name = models.CharField(_("name"), max_length=100)

    class Meta:
        abstract = True
        ordering = ["name"]

    def __str__(self):
        return self.name

    def clean(self):
        super().clean()
        if self.hub_id and self.city_id and self.hub.city_id != self.city_id:
            raise ValidationError({"hub": _("The vendor must be in the same city.")})


class Zone(Located, HubServedLocation):
    # Orders go to the nearest vendor (see routing.vendor_for) unless one is set here.
    hub = models.ForeignKey(
        Hub,
        on_delete=models.PROTECT,
        related_name="zones",
        null=True,
        blank=True,
        verbose_name=_("always use this vendor"),
        help_text="Leave empty to send orders to the nearest vendor.",
    )
    delivery_fee = models.DecimalField(
        _("delivery fee (BDT)"), max_digits=12, decimal_places=2, validators=[MinValueValidator(0)]
    )

    class Meta(HubServedLocation.Meta):
        constraints = [
            models.UniqueConstraint(fields=["city", "name"], name="zone_unique_city_name"),
            models.CheckConstraint(
                condition=models.Q(delivery_fee__gte=0), name="zone_delivery_fee_gte_0"
            ),
        ]


class PickupPoint(HubServedLocation):
    hub = models.ForeignKey(
        Hub, on_delete=models.PROTECT, related_name="pickup_points", verbose_name=_("vendor")
    )
    address = models.TextField(_("address"), blank=True)


class Page(TimeStampedModel):
    """A page of text, such as the refund policy."""

    title = models.CharField(_("title"), max_length=100)
    slug = models.SlugField(unique=True)
    body = models.TextField(_("text"), help_text="Leave an empty line between paragraphs.")
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["position", "pk"]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("page", args=[self.slug])


class SiteSetting(TimeStampedModel):
    key = models.SlugField(unique=True)
    value = models.JSONField(blank=True)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["key"]

    def __str__(self):
        return self.key


class AuditLogQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise PermissionError("Audit log entries cannot be changed.")

    def delete(self):
        raise PermissionError("Audit log entries cannot be deleted.")


class AuditLog(models.Model):
    """Append-only record of sensitive actions. Write through apps.core.audit.log()."""

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    # Keeps the entry attributable after the user is deleted.
    actor_label = models.CharField(max_length=200, blank=True)
    action = models.CharField(max_length=64, db_index=True)
    target_type = models.ForeignKey(
        ContentType, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    target_id = models.CharField(max_length=64, blank=True)
    changes = models.JSONField(default=dict, blank=True, encoder=DjangoJSONEncoder)
    reason = models.TextField(blank=True)
    ip = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    objects = AuditLogQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at", "-pk"]

    def __str__(self):
        return f"{self.action} at {self.created_at:%Y-%m-%d %H:%M}"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise PermissionError("Audit log entries cannot be changed.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("Audit log entries cannot be deleted.")
