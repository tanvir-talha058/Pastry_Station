from django import template
from django.templatetags.static import static

from apps.catalogue.customise import field_name as name_for
from apps.catalogue.models import Design, Product
from apps.catalogue.selectors import designs_on_cakes, products_on_sale

register = template.Library()


@register.filter
def field_name(design_pk, ask_pk):
    return name_for(design_pk, ask_pk)


@register.simple_tag
def cake_picture(look, is_slice=False):
    """Address of the drawn picture of a cake."""
    return static(f"img/cakes/{look}{'-slice' if is_slice else ''}.webp")


@register.simple_tag
def cake_pictures():
    """Every picture, for scripts."""
    return {
        f"{look}{suffix}": static(f"img/cakes/{look}{suffix}.webp")
        for look in Product.Look.values
        for suffix in ("", "-slice")
    }


@register.simple_tag
def shop_menu():
    """What the menu at the top of every page lists."""
    products = list(products_on_sale())
    used = {design.occasion for design in designs_on_cakes(products)}
    return {
        "products": products,
        "occasions": [choice for choice in Design.Occasion if choice in used],
    }
