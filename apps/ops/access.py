from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.urls import reverse

from apps.orders.models import Order

Status = Order.Status
BAKING_STATUSES = (Status.CONFIRMED, Status.BAKING, Status.READY)


def can_manage(user) -> bool:
    return user.has_perm("orders.change_order")


def can_see_customers(user) -> bool:
    """Bakers see what to make, not who it is for or what it costs."""
    return can_manage(user) or user.has_perm("orders.view_order")


def can_bake(user) -> bool:
    return user.has_perm("orders.bake_order")


def may_move(user, order, status) -> bool:
    if can_manage(user):
        return True
    return can_bake(user) and {order.status, status} <= set(BAKING_STATUSES)


def staff_only(allowed):
    """Let in staff who signed in with their authenticator and pass `allowed`."""

    def decorate(view):
        @wraps(view)
        def inner(request, *args, **kwargs):
            user = request.user
            if not (user.is_staff and user.is_active and user.is_verified()):
                return redirect_to_login(request.get_full_path(), reverse("admin:login"))
            if not allowed(user):
                raise PermissionDenied
            return view(request, *args, **kwargs)

        return inner

    return decorate
