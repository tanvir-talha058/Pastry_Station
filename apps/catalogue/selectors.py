from django.db.models import Prefetch, QuerySet

from .models import Choice, Customisation, Design, Product, Variant


def variants_on_sale() -> QuerySet[Variant]:
    return Variant.objects.filter(is_active=True, product__is_active=True).select_related("product")


def products_on_sale() -> QuerySet[Product]:
    variants = Variant.objects.filter(is_active=True)
    return (
        Product.objects.filter(is_active=True, variants__is_active=True)
        .distinct()
        .prefetch_related(Prefetch("variants", variants, to_attr="sizes"))
    )


def designs() -> QuerySet[Design]:
    """The design library, each design with the questions it `asks` and their `options`."""
    choices = Prefetch("choices", Choice.objects.filter(is_active=True), to_attr="options")
    asks = Customisation.objects.filter(is_active=True).prefetch_related(choices)
    return Design.objects.filter(is_active=True).prefetch_related(
        "products", Prefetch("customisations", asks, to_attr="asks")
    )


def designs_for(product) -> list[Design]:
    return [
        design
        for design in designs()
        if design.fits(product) and any(design.fits_size(size) for size in product.sizes)
    ]


def designs_on_cakes(products) -> list[Design]:
    """Every design that can be ordered, with the `cakes` it can go on."""
    result = []
    for design in designs():
        design.cakes = [
            product
            for product in products
            if design.fits(product) and any(design.fits_size(size) for size in product.sizes)
        ]
        design.colours = [
            option
            for ask in design.asks
            if ask.kind == Customisation.Kind.ONE
            for option in ask.options
            if option.colour
        ]
        if design.cakes:
            result.append(design)
    return result
