from django.db.models import QuerySet

from apps.accounts.selectors import scoped_hubs

from .models import Order, Review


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
