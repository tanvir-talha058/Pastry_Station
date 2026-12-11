from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from django.utils.translation import get_language
from django.utils.translation import gettext as _

from apps.catalogue.customise import Option
from apps.catalogue.models import Design, Variant
from apps.core import audit
from apps.core.models import PickupPoint
from apps.core.routing import vendor_for
from apps.core.settings_service import get_setting
from apps.scheduling.models import DeliverySlot, SlotDay

from .models import Order, OrderItem

# A slip can be undone one step at a time, until the order is handed over.
TRANSITIONS = {
    Order.Status.RECEIVED: {Order.Status.CONFIRMED, Order.Status.CANCELLED},
    Order.Status.CONFIRMED: {Order.Status.BAKING, Order.Status.CANCELLED},
    Order.Status.BAKING: {Order.Status.READY, Order.Status.CONFIRMED, Order.Status.CANCELLED},
    Order.Status.READY: {Order.Status.ON_THE_WAY, Order.Status.COMPLETED, Order.Status.BAKING},
    Order.Status.ON_THE_WAY: {Order.Status.COMPLETED, Order.Status.READY},
}


def allowed_statuses(order) -> set:
    """Where the order can go next. Collected orders are never sent out, and the rest always are."""
    allowed = set(TRANSITIONS.get(order.status, ()))
    if order.is_pickup:
        allowed.discard(Order.Status.ON_THE_WAY)
    elif order.status == Order.Status.READY:
        allowed.discard(Order.Status.COMPLETED)
    return allowed


class SlotUnavailable(Exception):
    pass


class PriceChanged(Exception):
    pass


@dataclass
class Line:
    key: str
    variant: Variant
    quantity: int
    message: str
    design: Design | None = None
    options: list[Option] = field(default_factory=list)

    @property
    def unit_price(self) -> Decimal:
        extras = sum((option.price for option in self.options), Decimal(0))
        return self.variant.price + (self.design.price if self.design else 0) + extras

    @property
    def total(self) -> Decimal:
        return self.unit_price * self.quantity


@dataclass
class Quote:
    subtotal: Decimal
    delivery_fee: Decimal
    total: Decimal


def quote(lines, place) -> Quote:
    subtotal = sum((line.total for line in lines), Decimal(0))
    fee = Decimal(0) if isinstance(place, PickupPoint) else place.delivery_fee
    return Quote(subtotal, fee, subtotal + fee)


def lead_time(lines) -> timedelta:
    default = get_setting("default_lead_time_hours", 24)
    hours = [line.variant.product.lead_time_hours for line in lines]
    return timedelta(hours=max(default if h is None else h for h in hours))


def last_order_date():
    return timezone.localdate() + timedelta(days=get_setting("order_window_days", 30))


def _bookable(slot, date, lines) -> bool:
    starts = timezone.make_aware(datetime.combine(date, slot.start))
    return (
        slot.is_active and starts >= timezone.now() + lead_time(lines) and date <= last_order_date()
    )


def _room(slot, slot_day) -> tuple[int, int]:
    """Places taken in a slot, and places there are."""
    capacity = slot_day.capacity if slot_day else None
    if capacity is None:
        capacity = slot.capacity
    if capacity is None:
        capacity = get_setting("default_slot_capacity", 10)
    taken = slot_day.orders.exclude(status=Order.Status.CANCELLED).count() if slot_day else 0
    return taken, capacity


def _has_room(slot, slot_day) -> bool:
    taken, capacity = _room(slot, slot_day)
    return taken < capacity


def slot_load(hub, date) -> list[dict]:
    """How full each of a vendor's slots is that day."""
    days = {day.slot_id: day for day in SlotDay.objects.filter(hub=hub, date=date)}
    result = []
    for slot in DeliverySlot.objects.filter(is_active=True):
        taken, capacity = _room(slot, days.get(slot.pk))
        percent = min(100, round(taken / capacity * 100)) if capacity else 100
        result.append({"slot": slot, "taken": taken, "capacity": capacity, "percent": percent})
    return result


def slots_for(hub, date, lines) -> list[tuple[DeliverySlot, bool]]:
    """Every slot that day, and whether it can still be booked."""
    days = {day.slot_id: day for day in SlotDay.objects.filter(hub=hub, date=date)}
    return [
        (slot, _bookable(slot, date, lines) and _has_room(slot, days.get(slot.pk)))
        for slot in DeliverySlot.objects.filter(is_active=True)
    ]


@transaction.atomic
def place_order(
    *, lines, place, slot, date, name, phone, address, note, checkout_key, expected_total
) -> Order:
    """Take a place in the nearest vendor's slot and record the order.

    Repeating a checkout_key changes nothing.
    """
    vendor = vendor_for(place)
    if vendor is None:
        raise SlotUnavailable
    slot_day, _new = SlotDay.objects.get_or_create(hub=vendor, slot=slot, date=date)
    slot_day = SlotDay.objects.select_for_update().get(pk=slot_day.pk)
    if existing := Order.objects.filter(checkout_key=checkout_key).first():
        return existing
    if not _bookable(slot, date, lines) or not _has_room(slot, slot_day):
        raise SlotUnavailable
    money = quote(lines, place)
    if money.total != expected_total:
        raise PriceChanged
    is_pickup = isinstance(place, PickupPoint)
    order = Order.objects.create(
        checkout_key=checkout_key,
        name=name,
        phone=phone,
        language=get_language(),
        note=note,
        hub=vendor,
        slot_day=slot_day,
        is_pickup=is_pickup,
        place=f"{place.name}, {place.city.name}",
        address=place.address if is_pickup else address,
        date=date,
        start=slot.start,
        end=slot.end,
        subtotal=money.subtotal,
        delivery_fee=money.delivery_fee,
        total=money.total,
    )
    OrderItem.objects.bulk_create(
        OrderItem(
            order=order,
            variant=line.variant,
            name=str(line.variant),
            look=line.variant.product.look,
            is_slice=line.variant.is_slice,
            message=line.message,
            design=line.design,
            design_name=line.design.name if line.design else "",
            design_image=line.design.image.name if line.design else "",
            options=[
                {"name": option.name, "value": option.value, "price": str(option.price)}
                for option in line.options
            ],
            unit_price=line.unit_price,
            quantity=line.quantity,
        )
        for line in lines
    )
    order.history.create(status=order.status)
    return order


@transaction.atomic
def change_status(order, status, *, actor=None, request=None) -> Order:
    order = Order.objects.select_for_update().get(pk=order.pk)
    if status not in allowed_statuses(order):
        raise ValueError(_("This order cannot be changed to that status."))
    changes = {"status": [order.status, str(status)]}
    order.status = status
    order.save(update_fields=["status"])
    order.history.create(status=status, actor=actor)
    audit.log("order.status", actor=actor, target=order, changes=changes, request=request)
    return order
