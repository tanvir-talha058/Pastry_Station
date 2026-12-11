"""What customers have ordered, what they have paid, and what is left."""

from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, DecimalField, F, OuterRef, Subquery, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.accounts.selectors import scoped_hubs
from apps.orders.models import Order
from apps.orders.selectors import orders_for
from apps.payments.models import Payment, VendorPayment

MONEY = DecimalField(max_digits=12, decimal_places=2)
PAID = Payment.Status.PAID


def with_money(orders):
    """Add what each order has had `received` and has `left` to pay."""
    paid = (
        Payment.objects.filter(order=OuterRef("pk"), status=PAID)
        .order_by()
        .values("order")
        .annotate(sum=Sum("amount"))
        .values("sum")
    )
    return orders.annotate(
        received=Coalesce(Subquery(paid, output_field=MONEY), Decimal(0), output_field=MONEY)
    ).annotate(left=F("total") - F("received"))


def _sum(rows, field) -> Decimal:
    return rows.aggregate(sum=Sum(field))["sum"] or Decimal(0)


def summary(user, days, vendor=None) -> dict:
    first = timezone.localdate() - timedelta(days=days - 1)
    every = orders_for(user)
    if vendor:
        every = every.filter(hub_id=vendor)
    live = every.exclude(status=Order.Status.CANCELLED)
    payments = Payment.objects.filter(order__in=every)
    received = payments.filter(status=PAID, paid_at__date__gte=first)
    owing = with_money(live).filter(left__gt=0)
    to_collect = _sum(owing, "left")

    methods = received.values("method").annotate(value=Sum("amount")).order_by("-value")
    most = max([row["value"] for row in methods], default=1)
    by_method = [
        {
            "label": Payment.Method(row["method"]).label,
            "value": row["value"],
            "percent": round(row["value"] / most * 100),
        }
        for row in methods
    ]

    to_vendors = VendorPayment.objects.all()
    if not user.is_superuser:
        to_vendors = to_vendors.filter(hub__in=scoped_hubs(user))
    if vendor:
        to_vendors = to_vendors.filter(hub_id=vendor)
    to_vendors = to_vendors.filter(date__gte=first)

    vendors = {}
    for field, rows in (
        ("ordered", live.filter(created_at__date__gte=first).values_list("hub__name", "total")),
        ("received", received.values_list("order__hub__name", "amount")),
        ("left", owing.values_list("hub__name", "left")),
        ("paid_out", to_vendors.values_list("hub__name", "amount")),
    ):
        for name, amount in rows:
            row = vendors.setdefault(
                name, {"name": name, "ordered": 0, "received": 0, "left": 0, "paid_out": 0}
            )
            row[field] += amount

    ordered = live.filter(created_at__date__gte=first)
    cancelled = with_money(every.filter(status=Order.Status.CANCELLED)).filter(received__gt=0)
    return {
        "ordered": _sum(ordered, "total"),
        "orders": ordered.aggregate(n=Count("pk"))["n"],
        "received": _sum(received, "amount"),
        "to_collect": to_collect,
        "owing_count": owing.count(),
        "owing": owing.select_related("hub").order_by("date", "start", "pk"),
        "payments": received.select_related("order", "recorded_by").order_by("-paid_at", "-pk"),
        "checking": payments.filter(status=Payment.Status.REVIEW).select_related("order"),
        "refunds": cancelled,
        "to_vendors": to_vendors.select_related("hub"),
        "paid_out": _sum(to_vendors, "amount"),
        "by_method": by_method,
        "by_vendor": sorted(vendors.values(), key=lambda row: -row["ordered"])
        if len(vendors) > 1
        else [],
    }


def csv_safe(value) -> str:
    """A customer's text must not run as a formula when the file is opened in Excel."""
    text = str(value)
    return f"'{text}" if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text
