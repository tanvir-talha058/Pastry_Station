from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from apps.orders.models import Order
from apps.orders.selectors import orders_for
from apps.orders.services import allowed_statuses, change_status

from . import selectors
from .access import can_bake, can_manage, can_see_customers, may_move, staff_only

PERIODS = (7, 30, 90)


def can_open(user):
    return can_see_customers(user) or can_bake(user)


def _day(value):
    try:
        return parse_date(value or "")
    except ValueError:
        return None


def _vendor(request):
    value = request.GET.get("vendor", "")
    return int(value) if value.isdecimal() and len(value) < 10 else None


@never_cache
@staff_only(can_open)
def board(request):
    context = selectors.board(
        request.user,
        day=_day(request.GET.get("day")),
        vendor=_vendor(request),
        text=request.GET.get("q", "").strip()[:60],
    )
    # Going back to a page needs all of it, not only the part htmx swaps.
    is_part = request.htmx and not request.htmx.history_restore_request
    return render(request, "ops/_board.html" if is_part else "ops/board.html", context)


@staff_only(can_open)
def pulse(request):
    return JsonResponse({"version": selectors.version(request.user)})


def _find(request, pk):
    orders = orders_for(request.user)
    if not can_see_customers(request.user):
        orders = orders.filter(status__in=selectors.BAKING_STATUSES)
    return get_object_or_404(orders.prefetch_related("items__variant", "history__actor"), pk=pk)


@staff_only(can_open)
def order(request, pk):
    found = selectors.dress(_find(request, pk), request.user, timezone.now())
    context = {"order": found, "customers": can_see_customers(request.user)}
    return render(request, "ops/_order.html", context)


@require_POST
@staff_only(can_open)
def move(request, pk):
    found = _find(request, pk)
    status = request.POST.get("status")
    was = found.status
    refused = JsonResponse({"error": _("This order cannot be moved there.")}, status=409)
    if status not in Order.Status.values or not may_move(request.user, found, status):
        return refused
    try:
        found = change_status(found, status, actor=request.user, request=request)
    except ValueError:
        return refused
    return JsonResponse(
        {
            "message": f"{found.number}: {found.get_status_display()}",
            "undo": was
            if was in allowed_statuses(found) and may_move(request.user, found, was)
            else None,
        }
    )


@staff_only(can_manage)
def sales(request):
    period = request.GET.get("days", "")
    days = int(period) if period.isdecimal() and int(period) in PERIODS else 30
    context = selectors.sales(request.user, days, _vendor(request))
    return render(request, "ops/sales.html", {**context, "periods": PERIODS})
