from django.db import models
from django.db.models import F, Q

from apps.core.models import Hub, TimeStampedModel


class DeliverySlot(TimeStampedModel):
    start = models.TimeField()
    end = models.TimeField()
    capacity = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        help_text="Orders per hub per day. Empty uses the default_slot_capacity setting.",
    )

    class Meta:
        ordering = ["start"]
        constraints = [
            models.CheckConstraint(condition=Q(end__gt=F("start")), name="slot_ends_after_start")
        ]

    def __str__(self):
        return f"{self.start:%H:%M}-{self.end:%H:%M}"


class SlotDay(models.Model):
    """One slot at one hub on one date. Locked while an order takes a place in it."""

    hub = models.ForeignKey(Hub, on_delete=models.PROTECT, related_name="+")
    slot = models.ForeignKey(DeliverySlot, on_delete=models.PROTECT, related_name="days")
    date = models.DateField()
    capacity = models.PositiveSmallIntegerField(
        null=True, blank=True, help_text="0 closes the slot. Empty uses the slot's own capacity."
    )

    class Meta:
        ordering = ["-date", "slot"]
        constraints = [
            models.UniqueConstraint(fields=["hub", "slot", "date"], name="slot_day_unique")
        ]

    def __str__(self):
        return f"{self.hub} {self.date} {self.slot}"
