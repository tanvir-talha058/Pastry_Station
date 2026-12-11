import logging
import uuid

from django.conf import settings
from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import translation
from django.utils.translation import gettext as _
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from apps.core.limits import allow
from apps.orders.models import Order

from . import sslcommerz
from .models import Payment
from .services import confirm, due_now, online_on

logger = logging.getLogger(__name__)


@require_POST
def pay(request, token):
    order = get_object_or_404(Order, token=token)
    due = due_now(order)
    if not online_on() or not due or not allow(f"pay:{order.pk}", 10, 3600):
        return redirect(order)
    payment = Payment.objects.create(order=order, amount=due, method=Payment.Method.ONLINE)
    try:
        page = sslcommerz.start(
            payment,
            settings.SITE_URL + reverse("pay-back"),
            settings.SITE_URL + reverse("pay-ipn"),
        )
    except sslcommerz.GatewayError:
        logger.exception("Payment %s could not be started", payment.reference)
        payment.status = Payment.Status.FAILED
        payment.save(update_fields=["status"])
        messages.error(request, _("The payment page did not open. Try again, or call us."))
        return redirect(order)
    return redirect(page)


def _settle(request) -> Payment | None:
    try:
        reference = uuid.UUID(request.POST.get("tran_id", ""))
    except ValueError:
        return None
    payment = Payment.objects.select_related("order").filter(reference=reference).first()
    if payment and online_on() and (val_id := request.POST.get("val_id", "")):
        payment = confirm(payment, val_id)
    return payment


# SSLCommerz sends the customer back with a form post, so there is no CSRF token. Nothing in it
# is believed: confirm() asks SSLCommerz directly.
@csrf_exempt
@require_POST
def back(request):
    try:
        payment = _settle(request)
    except sslcommerz.GatewayError:
        logger.exception("A payment could not be checked")
        payment = None
        reference = request.POST.get("tran_id", "")
        try:
            payment = Payment.objects.filter(reference=uuid.UUID(reference)).first()
        except ValueError:
            pass
    if not payment:
        return redirect("home")
    # The cookie does not come with a post from another site, so neither does the language.
    with translation.override(payment.order.language):
        return redirect(payment.order)


@csrf_exempt
@require_POST
def ipn(request):
    """SSLCommerz tells us directly too, in case the customer never comes back."""
    try:
        _settle(request)
    except sslcommerz.GatewayError:
        logger.exception("A payment could not be checked")
        return HttpResponse(status=502)
    return HttpResponse("ok")
