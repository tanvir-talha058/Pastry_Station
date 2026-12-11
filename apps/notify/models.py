from django.db import models


class Sms(models.Model):
    class Status(models.TextChoices):
        QUEUED = "queued", "Waiting"
        SENDING = "sending", "Sending"
        SENT = "sent", "Sent"
        FAILED = "failed", "Failed"

    phone = models.CharField(max_length=14)
    text = models.TextField()
    # Login codes: wiped once sent, and never shown to staff.
    is_secret = models.BooleanField(default=False)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.QUEUED)
    attempts = models.PositiveSmallIntegerField(default=0)
    error = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True)

    class Meta:
        ordering = ["-pk"]
        verbose_name = "SMS"
        verbose_name_plural = "SMS"

    def __str__(self):
        return f"{self.phone}: {self.get_status_display()}"
