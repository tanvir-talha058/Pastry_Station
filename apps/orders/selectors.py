from datetime import timedelta

from django.db.models import QuerySet, Sum
from django.utils import timezone

from apps.accounts.selectors import scoped_hubs

from .models import Order, OrderItem, Review


def orders_for(user) -> QuerySet[Order]:
    """The orders a staff user may see. Head office also sees those of closed vendors."""
    if user.is_superuser:
        return Order.objects.all()
    return Order.objects.filter(hub__in=scoped_hubs(user))


def reviews_of(product=None) -> list[Review]:
    """The newest reviews worth reading, of one cake or of all."""
    reviews = Review.objects.filter(is_published=True).exclude(text="").select_related("order")
    if product:
        reviews = reviews.filter(order__items__variant__product=product).distinct()
    return list(reviews[:6])


def open_order(phone, number) -> Order | None:
    """The order with this number, if it was placed from this phone."""
    return Order.objects.filter(pk=number, phone=phone).first()


def best_seller() -> int | None:
    """The cake sold most in the last 90 days, once there are enough sales to say so."""
    sold = (
        OrderItem.objects.filter(order__created_at__gte=timezone.now() - timedelta(days=90))
        .exclude(order__status=Order.Status.CANCELLED)
        .values("variant__product")
        .annotate(count=Sum("quantity"))
        .filter(count__gte=10, variant__product__isnull=False)
        .order_by("-count")
        .first()
    )
    return sold["variant__product"] if sold else None
