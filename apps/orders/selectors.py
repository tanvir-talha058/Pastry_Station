from django.db.models import QuerySet

from apps.accounts.selectors import scoped_hubs

from .models import Order


def orders_for(user) -> QuerySet[Order]:
    """The orders a staff user may see. Head office also sees those of closed vendors."""
    if user.is_superuser:
        return Order.objects.all()
    return Order.objects.filter(hub__in=scoped_hubs(user))
