"""The text messages that go out about an order."""

from django.conf import settings
from django.utils import formats, translation
from django.utils.translation import gettext as _

from apps.core.phone import normalize_bd_phone
from apps.notify.services import send_sms

from .models import Order


def _link(order) -> str:
    return settings.SITE_URL + order.get_absolute_url()


def _when(order) -> str:
    return f"{formats.date_format(order.date, 'j M')}, {formats.time_format(order.start, 'g:i A')}"


def order_placed(order):
    with translation.override(order.language):
        text = _("Pastry Station: we have your order %(number)s, total Tk %(total)s. %(link)s") % {
            "number": order.number,
            "total": f"{order.total:.0f}",
            "link": _link(order),
        }
    send_sms(order.phone, text)
    if order.hub.phone:
        with translation.override("en"):
            text = f"New order {order.number} for {_when(order)}. {settings.SITE_URL}/ops/"
        send_sms(normalize_bd_phone(order.hub.phone), text)


def status_changed(order):
    with translation.override(order.language):
        values = {"number": order.number, "when": _when(order), "link": _link(order)}
        if order.status == Order.Status.CONFIRMED:
            text = _("Pastry Station: order %(number)s is confirmed for %(when)s. %(link)s")
        elif order.status == Order.Status.ON_THE_WAY:
            text = _("Pastry Station: your cake is on the way. Order %(number)s. %(link)s")
        elif order.status == Order.Status.READY and order.is_pickup:
            text = _("Pastry Station: order %(number)s is ready to collect. %(link)s")
        elif order.status == Order.Status.COMPLETED:
            text = _("Pastry Station: thank you! Tell us how the cake was: %(link)s")
        elif order.status == Order.Status.CANCELLED:
            text = _("Pastry Station: order %(number)s is cancelled. %(link)s")
        else:
            return
        text %= values
    send_sms(order.phone, text)


def reminder(reminder):
    with translation.override(reminder.language):
        text = _("Pastry Station: last year you ordered a cake for %(date)s. Order again: %(link)s")
        text %= {
            "date": formats.date_format(reminder.date, "j F"),
            "link": _link(reminder.order),
        }
    send_sms(reminder.order.phone, text)
