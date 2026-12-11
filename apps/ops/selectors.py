import re
from datetime import datetime, timedelta

from django.db.models import Count, F, Max, Q, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.core.models import Hub
from apps.orders.models import Order, OrderItem
from apps.orders.selectors import orders_for
from apps.orders.services import allowed_statuses, slot_load

from .access import BAKING_STATUSES, can_see_customers, may_move
from .money import with_money

Status = Order.Status
COLUMNS = [status for status in Status if status != Status.CANCELLED]
DONE = (Status.COMPLETED, Status.CANCELLED)


def version(user) -> int:
    """Changes whenever an order this person can see arrives or moves on."""
    return orders_for(user).aggregate(last=Max("history__pk"))["last"] or 0


def vendors_for(user):
    return Hub.objects.filter(pk__in=orders_for(user).values("hub")).distinct()


def move_label(order, status) -> str:
    if status == Status.COMPLETED:
        return _("Collected") if order.is_pickup else _("Delivered")
    order_of = list(Status)
    if order_of.index(status) < order_of.index(order.status):
        return _("Back to %(status)s") % {"status": Status(status).label}
    return {
        Status.CONFIRMED: _("Confirm"),
        Status.BAKING: _("Start baking"),
        Status.READY: _("Mark ready"),
        Status.ON_THE_WAY: _("Send out"),
        Status.CANCELLED: _("Cancel order"),
    }[status]


def dress(order, user, now):
    """Add what the board shows about an order."""
    start = timezone.make_aware(datetime.combine(order.date, order.start))
    end = timezone.make_aware(datetime.combine(order.date, order.end))
    made = order.status in (Status.READY, Status.ON_THE_WAY)
    order.is_late = order.status not in DONE and now > (end if made else start)
    order.moves = [
        {"status": status.value, "label": move_label(order, status)}
        for status in Status
        if status in allowed_statuses(order) and may_move(user, order, status)
    ]
    steps = list(Status)
    here = steps.index(order.status)
    order.next_move = next(
        (
            move
            for move in order.moves
            if move["status"] != Status.CANCELLED and steps.index(move["status"]) > here
        ),
        None,
    )
    return order


def _search(orders, text, user):
    found = Q(items__name__icontains=text) | Q(items__message__icontains=text)
    if number := re.fullmatch(r"(?:PS-?)?0*(\d{1,9})", text, re.IGNORECASE):
        found |= Q(pk=int(number[1]))
    if can_see_customers(user):
        found |= Q(name__icontains=text) | Q(phone__contains=text.lstrip("0") or text)
    return orders.filter(pk__in=orders.filter(found).values("pk"))


def board(user, *, day=None, vendor=None, text="") -> dict:
    today, now = timezone.localdate(), timezone.now()
    customers = can_see_customers(user)
    visible = list(COLUMNS) if customers else list(BAKING_STATUSES)
    everything = orders_for(user).filter(status__in=visible)
    if vendor:
        everything = everything.filter(hub_id=vendor)
    active = everything.exclude(status__in=DONE)

    shown = (
        everything.filter(date=day)
        if day
        else everything.filter(~Q(status__in=DONE) | Q(date=today))
    )
    if text:
        shown = _search(everything, text, user)
    shown = (
        with_money(shown)
        .select_related("hub")
        .prefetch_related("items")
        .order_by("date", "start", "pk")
    )
    columns = {status: [] for status in visible}
    for order in shown:
        columns[order.status].append(dress(order, user, now))

    late = sum(dress(order, user, now).is_late for order in active)
    per_day = dict(active.values_list("date").annotate(n=Count("pk")))
    days = [today + timedelta(days=n) for n in range(7)]
    if day and day not in days:
        days.append(day)
    most = max([per_day.get(d, 0) for d in days] + [1])
    vendors = list(vendors_for(user))
    hub = next((v for v in vendors if v.pk == vendor), vendors[0] if len(vendors) == 1 else None)
    stats = [
        {"label": _("Late"), "value": late, "is_bad": late > 0},
        {"label": _("Due today"), "value": per_day.get(today, 0)},
    ]
    if customers:
        new = active.filter(status=Status.RECEIVED).count()
        sales = (
            orders_for(user)
            .exclude(status=Status.CANCELLED)
            .filter(created_at__date=today, **({"hub_id": vendor} if vendor else {}))
            .aggregate(sum=Sum("total"))["sum"]
        )
        stats.insert(0, {"label": _("To confirm"), "value": new})
        stats.append({"label": _("Sales today"), "value": sales or 0, "is_money": True})
    else:
        stats.append({"label": _("To bake"), "value": active.exclude(status=Status.READY).count()})
    return {
        "columns": [
            {
                "status": status.value,
                "label": _("New") if status == Status.RECEIVED else status.label,
                "orders": orders,
            }
            for status, orders in ((Status(s), o) for s, o in columns.items())
        ],
        "stats": stats,
        "days": [
            {
                "date": d,
                "count": per_day.get(d, 0),
                "percent": round(per_day.get(d, 0) / most * 100),
                "is_today": d == today,
            }
            for d in days
        ],
        "all_count": sum(per_day.values()),
        "vendors": vendors if len(vendors) > 1 else [],
        "slots": slot_load(hub, day) if hub and day else [],
        "slots_vendor": hub,
        "day": day,
        "vendor": vendor,
        "text": text,
        "customers": customers,
        "version": version(user),
    }


def _ranked(rows) -> list[dict]:
    rows = [row for row in rows if row["value"]]
    most = max([row["value"] for row in rows] + [1])
    return [{**row, "percent": round(row["value"] / most * 100)} for row in rows]


def sales(user, days, vendor=None) -> dict:
    today = timezone.localdate()
    first = today - timedelta(days=days - 1)
    orders = orders_for(user).exclude(status=Status.CANCELLED)
    if vendor:
        orders = orders.filter(hub_id=vendor)
    period = orders.filter(created_at__date__gte=first)
    before = orders.filter(
        created_at__date__gte=first - timedelta(days=days), created_at__date__lt=first
    )

    def total(rows):
        sums = rows.aggregate(orders=Count("pk"), sales=Sum("total"))
        return {"orders": sums["orders"], "sales": sums["sales"] or 0}

    found = {
        row["day"]: row
        for row in period.annotate(day=TruncDate("created_at"))
        .values("day")
        .annotate(orders=Count("pk"), sales=Sum("total"))
        .order_by()
    }
    chart = []
    for n in range(days):
        day = first + timedelta(days=n)
        row = found.get(day, {})
        chart.append({"date": day, "orders": row.get("orders", 0), "sales": row.get("sales", 0)})
    now, was = total(period), total(before)

    def change(key):
        if not was[key]:
            return None
        percent = round((now[key] - was[key]) / was[key] * 100)
        return {"is_up": percent >= 0, "percent": abs(percent)}

    items = OrderItem.objects.filter(order__in=period)
    by_vendor = period.values(label=F("hub__name")).annotate(value=Sum("total")).order_by("-value")
    return {
        "chart": chart,
        "total": now,
        "change": {"orders": change("orders"), "sales": change("sales")},
        "average": now["sales"] / now["orders"] if now["orders"] else 0,
        "cakes": _ranked(
            items.values(label=F("name"))
            .annotate(value=Sum("quantity"))
            .order_by("-value", "label")[:6]
        ),
        "designs": _ranked(
            items.exclude(design_name="")
            .values(label=F("design_name"))
            .annotate(value=Sum("quantity"))
            .order_by("-value", "label")[:6]
        ),
        "by_vendor": _ranked(by_vendor[:8]) if len(by_vendor) > 1 else [],
        "vendors": list(vendors_for(user)),
        "vendor": vendor,
        "period": days,
    }


def baking(user, day) -> dict:
    """Every cake to make for a day, and how many of each."""
    orders = (
        orders_for(user)
        .filter(date=day, status__in=BAKING_STATUSES)
        .prefetch_related("items")
        .order_by("start", "pk")
    )
    cakes, totals = [], {}
    for order in orders:
        for item in order.items.all():
            cakes.append({"order": order, "item": item})
            row = totals.setdefault(
                item.name, {"name": item.name, "item": item, "quantity": 0, "done": 0}
            )
            row["quantity"] += item.quantity
            if order.status == Status.READY:
                row["done"] += item.quantity
    return {
        "cakes": cakes,
        "totals": sorted(totals.values(), key=lambda row: (-row["quantity"], row["name"])),
        "count": sum(row["quantity"] for row in totals.values()),
        "done": sum(row["done"] for row in totals.values()),
    }


def next_orders(user, limit=7) -> list:
    """The orders due soonest, with what is left to pay on each."""
    orders = orders_for(user).exclude(status__in=DONE)
    if not can_see_customers(user):
        orders = orders.filter(status__in=BAKING_STATUSES)
    orders = with_money(orders).prefetch_related("items").order_by("date", "start", "pk")
    now = timezone.now()
    return [dress(order, user, now) for order in orders[:limit]]
