from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.core.serializers.json import DjangoJSONEncoder
from django.core.validators import MinValueValidator
from django.db import models
from django.utils.translation import gettext_lazy as _


class TimeStampedModel(models.Model):
    is_active = models.BooleanField(_("active"), default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class City(TimeStampedModel):
    name = models.CharField(_("name"), max_length=100)
    slug = models.SlugField(unique=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "cities"

    def __str__(self):
        return self.name


class Hub(TimeStampedModel):
    city = models.ForeignKey(City, on_delete=models.PROTECT, related_name="hubs")
    name = models.CharField(_("name"), max_length=100)
    slug = models.SlugField(unique=True)
    address = models.TextField(_("address"), blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def clean(self):
        super().clean()
        if self.pk and (
            self.zones.exclude(city_id=self.city_id).exists()
            or self.pickup_points.exclude(city_id=self.city_id).exists()
        ):
            raise ValidationError(
                {"city": _("This hub still serves zones or pickup points in another city.")}
            )


class HubServedLocation(TimeStampedModel):
    """A place customers choose. Its hub decides where their order is made."""

    city = models.ForeignKey(City, on_delete=models.PROTECT, related_name="%(class)ss")
    name = models.CharField(_("name"), max_length=100)

    class Meta:
        abstract = True
        ordering = ["name"]

    def __str__(self):
        return self.name

    def clean(self):
        super().clean()
        if self.hub_id and self.city_id and self.hub.city_id != self.city_id:
            raise ValidationError({"hub": _("The hub must be in the same city.")})


class Zone(HubServedLocation):
    hub = models.ForeignKey(Hub, on_delete=models.PROTECT, related_name="zones")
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
    hub = models.ForeignKey(Hub, on_delete=models.PROTECT, related_name="pickup_points")
    address = models.TextField(_("address"), blank=True)


class SiteSetting(TimeStampedModel):
    key = models.SlugField(unique=True)
    value = models.JSONField()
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
