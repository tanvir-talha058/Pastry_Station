from django import template

from apps.ops import selectors
from apps.ops.access import can_bake, can_see_customers

register = template.Library()


@register.simple_tag(takes_context=True)
def shop_stats(context):
    """Today's figures for the admin's front page, or None for staff who do not handle orders."""
    user = context["request"].user
    if not (can_see_customers(user) or can_bake(user)):
        return None
    return selectors.board(user)["stats"]
