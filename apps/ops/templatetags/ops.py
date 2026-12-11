from django import template

from apps.ops import selectors
from apps.ops.access import can_bake, can_manage, can_see_customers
from apps.ops.money import summary
from apps.orders.models import Review

register = template.Library()


@register.simple_tag(takes_context=True)
def shop_stats(context):
    """Today's figures for the admin's front page, or None for staff who do not handle orders."""
    user = context["request"].user
    if not (can_see_customers(user) or can_bake(user)):
        return None
    return {
        "stats": selectors.board(user)["stats"],
        "money": summary(user, 30) if can_manage(user) else None,
        "reviews": Review.objects.filter(is_published=False).count(),
    }
