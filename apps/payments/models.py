import uuid

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.orders.models import Order


class Payment(models.Model):
    class Method(models.TextChoices):
        ONLINE = "online", _("Online")
        BKASH = "bkash", _("bKash")
        NAGAD = "nagad", _("Nagad")
        BANK = "bank", _("Bank")
        CASH = "cash", _("Cash")

    class Status(models.TextChoices):
        STARTED = "started", _("Not finished")
        PAID = "paid", _("Paid")
        FAILED = "failed", _("Failed")
        REVIEW = "review", _("Needs checking")

    reference = models.UUIDField(unique=True, default=uuid.uuid4, editable=False)
    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name="payments")
    amount = models.DecimalField(
        _("amount"), max_digits=12, decimal_places=2, validators=[MinValueValidator(1)]
    )
    method = models.CharField(_("method"), max_length=10, choices=Method.choices)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.STARTED)
    provider_reference = models.CharField(max_length=100, blank=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    paid_at = models.DateTimeField(null=True)

    class Meta:
        ordering = ["pk"]

    def __str__(self):
        return f"{self.order}: ৳{self.amount} {self.get_method_display()}"
