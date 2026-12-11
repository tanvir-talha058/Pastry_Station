import json

from django.shortcuts import get_object_or_404, render

from .models import Design
from .selectors import designs_for, designs_on_cakes, products_on_sale

SORTS = {"low": lambda design: design.price, "high": lambda design: -design.price}


def _for_preview(design) -> dict:
    """What the 3D preview needs to know about a design."""
    cakes = []
    for cake in design.cakes:
        size = next(size for size in cake.sizes if not size.is_slice)
        cakes.append(
            {
                "name": cake.name,
                "look": cake.look,
                "url": cake.get_absolute_url(),
                "price": float(size.price),
            }
        )
    return {
        "id": design.pk,
        "name": design.name,
        "description": design.description,
        "price": float(design.price),
        "photo": design.image.url,
        "decoration": design.decoration,
        "colour": design.colour,
        "colours": [
            {"id": c.pk, "name": c.name, "colour": c.colour, "price": float(c.price)}
            for c in design.colours
        ],
        "cakes": cakes,
    }


def designs(request):
    everything = designs_on_cakes(list(products_on_sale()))
    used = {design.occasion for design in everything}
    occasion = request.GET.get("occasion", "")
    sort = request.GET.get("sort", "")
    shown = [design for design in everything if occasion not in used or design.occasion == occasion]
    if sort in SORTS:
        shown.sort(key=SORTS[sort])
    for design in shown:
        design.preview = json.dumps(_for_preview(design))
    return render(
        request,
        "catalogue/designs.html",
        {
            "designs": shown,
            "occasions": [choice for choice in Design.Occasion if choice in used],
            "occasion": occasion if occasion in used else "",
            "sort": sort,
        },
    )


def product(request, slug):
    cake = get_object_or_404(products_on_sale(), slug=slug)
    chosen = request.GET.get("design", "")
    has_whole = any(not size.is_slice for size in cake.sizes)
    return render(
        request,
        "catalogue/product.html",
        {
            "product": cake,
            "designs": designs_for(cake) if has_whole else [],
            "chosen_design": int(chosen) if chosen.isdecimal() else None,
        },
    )
