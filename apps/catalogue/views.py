import json

from django.shortcuts import get_object_or_404, render

from apps.core.seo import product_data, share_picture
from apps.orders.photos import photo_price
from apps.orders.selectors import reviews_of

from .models import Design
from .selectors import designs_for, designs_on_cakes, products_on_sale

SORTS = {"low": lambda design: design.price, "high": lambda design: -design.price}


def _for_preview(design) -> dict:
    """What the 3D preview needs to know about a design."""
    cakes = []
    for cake in design.cakes:
        size = next(size for size in cake.sizes if design.fits_size(size))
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
    available = designs_for(cake)
    picked = next((d for d in available if str(d.pk) == chosen), None)
    # Start on a size that the chosen design fits.
    size = next((s for s in cake.sizes if picked and picked.fits_size(s)), cake.sizes[0])
    return render(
        request,
        "catalogue/product.html",
        {
            "product": cake,
            "designs": available,
            "chosen_design": picked.pk if picked else None,
            "chosen_size": size,
            "data": product_data(request, cake),
            "share": share_picture(cake.look),
            "reviews": reviews_of(cake),
            "photo_price": photo_price(),
        },
    )
