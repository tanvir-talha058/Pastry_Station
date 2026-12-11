import logging
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .backends import BACKENDS, SmsError
from .models import Sms

logger = logging.getLogger(__name__)
MAX_ATTEMPTS = 3
# Later than this the news is stale.
KEEP_TRYING = timedelta(hours=1)


def sms_on() -> bool:
    return settings.SMS_BACKEND in BACKENDS


def send_sms(phone, text, *, is_secret=False) -> Sms | None:
    """Send a message once the current transaction is saved. Never raises."""
    if not sms_on() or not phone:
        return None
    sms = Sms.objects.create(phone=phone, text=text, is_secret=is_secret)
    transaction.on_commit(lambda: _hand_over(sms.pk))
    return sms


def _hand_over(pk):
    from .tasks import deliver

    try:
        deliver.delay(pk)
    except Exception:  # The queue is down. retry_unsent picks it up later.
        logger.exception("SMS %s could not be queued", pk)


def deliver_now(pk):
    now = timezone.now()
    # Claimed in one query, so two workers never send it twice.
    claimed = Sms.objects.filter(pk=pk, status=Sms.Status.QUEUED).update(status=Sms.Status.SENDING)
    if not claimed:
        return
    sms = Sms.objects.get(pk=pk)
    sms.attempts += 1
    try:
        BACKENDS[settings.SMS_BACKEND](sms.phone, sms.text)
    except (SmsError, ValueError, KeyError) as error:
        sms.error = str(error)[:300]
        final = sms.attempts >= MAX_ATTEMPTS or now - sms.created_at > KEEP_TRYING
        sms.status = Sms.Status.FAILED if final else Sms.Status.QUEUED
        logger.error("SMS %s failed: %s", pk, sms.error)
    else:
        sms.status, sms.sent_at, sms.error = Sms.Status.SENT, now, ""
    if sms.is_secret and sms.status in (Sms.Status.SENT, Sms.Status.FAILED):
        sms.text = ""
    sms.save()


def retry_unsent():
    waiting = Sms.objects.filter(
        status=Sms.Status.QUEUED,
        created_at__lt=timezone.now() - timedelta(seconds=45),
    )
    for pk in waiting.values_list("pk", flat=True)[:50]:
        deliver_now(pk)
