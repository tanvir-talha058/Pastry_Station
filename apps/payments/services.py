from decimal import ROUND_UP, Decimal

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.core import audit
from apps.core.settings_service import get_setting
from apps.orders.models import Order

from . import sslcommerz
from .models import Payment

CLOSED = (Order.Status.CANCELLED, Order.Status.COMPLETED)


def online_on() -> bool:
    return bool(settings.SSLCOMMERZ_STORE_ID and settings.SSLCOMMERZ_PASSWORD)


def due_now(order) -> Decimal:
    """What is left of the advance."""
    if order.status in CLOSED:
        return Decimal(0)
    percent = Decimal(str(get_setting("default_advance_percent", 50)))
    advance = (order.total * percent / 100).quantize(Decimal(1), ROUND_UP)
    return max(min(advance, order.total) - order.paid, Decimal(0))


def confirm(payment, val_id) -> Payment:
    """Mark a payment paid, once SSLCommerz agrees. Repeating it changes nothing."""
    if payment.status == Payment.Status.PAID:
        return payment
    verdict = sslcommerz.check(payment, val_id)
    with transaction.atomic():
        payment = Payment.objects.select_for_update().get(pk=payment.pk)
        if payment.status == Payment.Status.PAID or verdict == "no":
            return payment
        payment.provider_reference = val_id[:100]
        payment.status = Payment.Status.PAID if verdict == "paid" else Payment.Status.REVIEW
        payment.paid_at = timezone.now() if verdict == "paid" else None
        payment.save()
        audit.log(
            "payment.online",
            target=payment.order,
            changes={"amount": str(payment.amount), "status": payment.status},
        )
    return payment


@transaction.atomic
def record(order, amount, method, *, actor, request=None) -> Payment:
    """Money a member of staff has received."""
    payment = Payment.objects.create(
        order=order,
        amount=amount,
        method=method,
        status=Payment.Status.PAID,
        recorded_by=actor,
        paid_at=timezone.now(),
    )
    audit.log(
        "payment.recorded",
        actor=actor,
        target=order,
        changes={"amount": str(amount), "method": method},
        request=request,
    )
    return payment
