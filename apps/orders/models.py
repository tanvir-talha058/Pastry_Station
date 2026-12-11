import uuid
from decimal import ROUND_DOWN, Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from apps.catalogue.models import Design, Variant
from apps.core.models import Hub, TimeStampedModel
from apps.scheduling.models import SlotDay


class Coupon(TimeStampedModel):
    """A discount customers type in. Either a percentage or an amount."""

    code = models.CharField(max_length=20, unique=True, help_text="Such as EID25.")
    percent = models.PositiveSmallIntegerField(
        null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(100)]
    )
    amount = models.DecimalField(
        "amount (BDT)",
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(1)],
    )
    min_subtotal = models.DecimalField(
        "smallest order (BDT)", max_digits=12, decimal_places=2, default=0
    )
    starts_on = models.DateField(null=True, blank=True)
    ends_on = models.DateField(null=True, blank=True, help_text="The last day it works.")
    max_uses = models.PositiveIntegerField(
        null=True, blank=True, help_text="Leave empty for no limit."
    )
    once_per_customer = models.BooleanField(default=True)

    class Meta:
        ordering = ["-pk"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(percent__isnull=False, amount__isnull=True)
                | models.Q(percent__isnull=True, amount__isnull=False),
                name="coupon_percent_or_amount",
                violation_error_message="Give either a percentage or an amount.",
            )
        ]

    def __str__(self):
        return self.code

    def clean(self):
        super().clean()
        self.code = self.code.strip().upper()

    def discount_on(self, subtotal) -> Decimal:
        off = subtotal * self.percent / 100 if self.percent else self.amount
        # Whole taka, and never more than the cakes cost.
        return min(Decimal(off).quantize(Decimal(1), ROUND_DOWN), subtotal)


class Order(models.Model):
    class Status(models.TextChoices):
        RECEIVED = "received", _("Received")
        CONFIRMED = "confirmed", _("Confirmed")
        BAKING = "baking", _("Baking")
        READY = "ready", _("Ready")
        ON_THE_WAY = "on_the_way", _("On the way")
        COMPLETED = "completed", _("Completed")
        CANCELLED = "cancelled", _("Cancelled")

    # The token is the customer's only key to their order, so it must not be guessable.
    token = models.UUIDField(unique=True, default=uuid.uuid4, editable=False)
    checkout_key = models.UUIDField(unique=True, editable=False)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.RECEIVED)
    name = models.CharField(_("name"), max_length=100)
    phone = models.CharField(_("mobile number"), max_length=14, db_index=True)
    language = models.CharField(max_length=5)
    note = models.CharField(max_length=300, blank=True)
    hub = models.ForeignKey(
        Hub, on_delete=models.PROTECT, related_name="orders", verbose_name=_("vendor")
    )
    slot_day = models.ForeignKey(SlotDay, on_delete=models.PROTECT, related_name="orders")
    # Copied at order time, so later edits to prices, places or hours leave the order alone.
    is_pickup = models.BooleanField()
    place = models.CharField(max_length=210)
    address = models.CharField(max_length=300, blank=True)
    date = models.DateField()
    start = models.TimeField()
    end = models.TimeField()
    subtotal = models.DecimalField(max_digits=12, decimal_places=2)
    coupon = models.ForeignKey(
        Coupon, null=True, on_delete=models.SET_NULL, related_name="orders", editable=False
    )
    coupon_code = models.CharField(max_length=20, blank=True)
    discount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    delivery_fee = models.DecimalField(max_digits=12, decimal_places=2)
    total = models.DecimalField(max_digits=12, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-pk"]
        permissions = [("bake_order", "Can bake orders")]

    def __str__(self):
        return self.number

    def get_absolute_url(self):
        return reverse("order", args=[self.token])

    @property
    def paid(self) -> Decimal:
        return self.payments.filter(status="paid").aggregate(sum=models.Sum("amount"))[
            "sum"
        ] or Decimal(0)

    @property
    def to_pay(self) -> Decimal:
        return max(self.total - self.paid, Decimal(0))

    @property
    def steps(self) -> list[dict]:
        """The stages of this order, for showing how far along it is."""
        stages = [s for s in self.Status if s != self.Status.CANCELLED]
        if self.is_pickup:
            stages.remove(self.Status.ON_THE_WAY)
        here = stages.index(self.status) if self.status in stages else -1
        return [
            {"label": stage.label, "is_done": n <= here, "is_now": n == here}
            for n, stage in enumerate(stages)
        ]

    @property
    def number(self):
        return f"PS-{self.pk:05d}"


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    variant = models.ForeignKey(Variant, null=True, on_delete=models.SET_NULL, related_name="+")
    name = models.CharField(max_length=150)
    look = models.CharField(max_length=20)
    is_slice = models.BooleanField()
    message = models.CharField(max_length=40, blank=True)
    design = models.ForeignKey(Design, null=True, on_delete=models.SET_NULL, related_name="+")
    design_name = models.CharField(max_length=100, blank=True)
    # Points at the photo the customer saw, even if the design is given a new one.
    design_image = models.ImageField(blank=True)
    options = models.JSONField(default=list, blank=True)
    # What was picked, for ordering the same again.
    answers = models.JSONField(default=dict, blank=True, editable=False)
    photo = models.ImageField("customer's photo", blank=True)
    # For one cake, with its design and options.
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    quantity = models.PositiveSmallIntegerField()

    class Meta:
        ordering = ["pk"]

    def __str__(self):
        return f"{self.quantity} × {self.name}"

    @property
    def photo_url(self) -> str:
        return self.photo.url if self.photo else ""

    @property
    def total(self):
        return self.unit_price * self.quantity


class OrderStatusHistory(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="history")
    status = models.CharField(max_length=20, choices=Order.Status.choices)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["pk"]

    def __str__(self):
        return f"{self.order}: {self.get_status_display()}"


class Review(models.Model):
    """What a customer thought. Shown once staff have read it."""

    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name="review")
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    text = models.TextField(max_length=500, blank=True)
    is_published = models.BooleanField(default=False, help_text="Show it on the website.")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-pk"]

    def __str__(self):
        return f"{self.order}: {self.rating} out of 5"

    @property
    def name(self) -> str:
        """First name only, as it is shown to everyone."""
        return self.order.name.split()[0] if self.order.name.split() else ""


class Reminder(models.Model):
    """One text, a year on, for a customer who asked for it."""

    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name="reminder")
    date = models.DateField(help_text="The day the cake was for.")
    language = models.CharField(max_length=5)
    send_on = models.DateField(db_index=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["send_on"]

    def __str__(self):
        return f"{self.order}: {self.send_on}"
