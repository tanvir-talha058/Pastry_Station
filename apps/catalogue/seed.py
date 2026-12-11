from datetime import time
from decimal import Decimal
from pathlib import Path

from django.core.files import File
from django.db import transaction

from apps.scheduling.models import DeliverySlot

from .models import Choice, Customisation, Design, Product, Variant

# BRD reference prices. Edited in the admin.
CAKES = [
    ("premium-coconut", "Premium Coconut", "প্রিমিয়াম কোকোনাট", "coconut", 1000, 130),
    ("creamy", "Creamy", "ক্রিমি", "creamy", 1200, 150),
    ("pandan", "Pandan", "পান্দান", "pandan", 1200, 150),
    ("chocolate", "Chocolate", "চকলেট", "chocolate", 1200, 150),
    ("vanilla", "Vanilla", "ভ্যানিলা", "vanilla", 1200, 150),
]
# Suggested prices until the founder sets real ones.
MORE_CAKES = [
    ("red-velvet", "Red Velvet", "রেড ভেলভেট", "redvelvet", 1400, 170),
    ("mango", "Mango", "ম্যাংগো", "mango", 1300, 160),
    ("strawberry", "Strawberry", "স্ট্রবেরি", "strawberry", 1300, 160),
    ("blueberry", "Blueberry", "ব্লুবেরি", "blueberry", 1400, 170),
    ("coffee", "Coffee", "কফি", "coffee", 1250, 150),
]
COLOURS = [
    ("Rose", "গোলাপি", "#d98fa3"),
    ("Peach", "পিচ", "#eeb392"),
    ("Lavender", "ল্যাভেন্ডার", "#b3a2d6"),
    ("Sky", "আকাশি", "#9dbfe0"),
    ("Sage", "হালকা সবুজ", "#a3bf9a"),
    ("Red", "লাল", "#c75563"),
]
# Picture and 3D design, names, occasion, suggested price, colour, whether customers may recolour.
DESIGNS = [
    ("roses", "Rose garden", "গোলাপ বাগান", "anniversary", 450, "#d98fa3", True),
    ("party", "Birthday lights", "জন্মদিনের আলো", "birthday", 250, "#d98fa3", True),
    ("tiered", "Pearl wedding", "মুক্তার সাজ", "wedding", 1500, "#f0cfd2", True),
    ("crescent", "Moon and stars", "চাঁদ তারা", "eid", 550, "#9dbfe0", True),
    ("berries", "Berry crown", "বেরির মুকুট", "anytime", 500, "#c2505c", False),
    ("butterflies", "Butterfly garden", "প্রজাপতির বাগান", "birthday", 500, "#b3a2d6", True),
    ("gilded", "Golden hour", "সোনালি আভা", "wedding", 650, "#ecd9c6", False),
    ("macarons", "Macaron ring", "ম্যাকারনের মালা", "anytime", 600, "#b3a2d6", True),
    ("hearts", "Sweet hearts", "ভালোবাসা", "anniversary", 350, "#d0606f", True),
    ("rainbow", "Little rainbow", "ছোট্ট রংধনু", "baby", 500, "#e6a0ad", True),
]
LIBRARY = Path(__file__).parent / "library"
# Placeholder hours until the founder sets real ones.
SLOTS = [(10, 12), (12, 15), (15, 18), (18, 21)]


@transaction.atomic
def seed_catalogue() -> dict[str, int]:
    """Create missing cakes and delivery slots. Existing rows are never changed."""
    created = {"Product": 0, "Variant": 0, "DeliverySlot": 0}
    for position, (slug, en, bn, look, cake, slice_) in enumerate(CAKES + MORE_CAKES):
        product, is_new = Product.objects.get_or_create(
            slug=slug,
            defaults={"name_en": en, "name_bn": bn, "look": look, "position": position},
        )
        if not is_new:
            continue
        created["Product"] += 1
        sizes = (
            ("1 lb cake", "১ পাউন্ড কেক", cake, False, 1),
            ("2 lb cake", "২ পাউন্ড কেক", cake * 2, False, 2),
            ("Slice", "স্লাইস", slice_, True, None),
        )
        for place, (name_en, name_bn, price, is_slice, pounds) in enumerate(sizes):
            Variant.objects.create(
                product=product,
                name_en=name_en,
                name_bn=name_bn,
                price=Decimal(price),
                is_slice=is_slice,
                pounds=pounds,
                position=place,
            )
            created["Variant"] += 1
    if not DeliverySlot.objects.exists():
        for start, end in SLOTS:
            DeliverySlot.objects.create(start=time(start), end=time(end))
            created["DeliverySlot"] += 1
    return created


@transaction.atomic
def seed_designs() -> int:
    """Create missing designs from the library. Existing ones are never changed."""
    created = 0
    for position, row in enumerate(DESIGNS):
        decoration, en, bn, occasion, price, colour, can_recolour = row
        if Design.objects.filter(name_en=en).exists():
            continue
        design = Design(
            name_en=en,
            name_bn=bn,
            occasion=occasion,
            decoration=decoration,
            colour=colour,
            price=price,
            position=position,
            # Two tiers need a bigger cake and another day.
            min_pounds=2 if decoration == "tiered" else None,
            extra_hours=24 if decoration == "tiered" else 0,
        )
        with (LIBRARY / f"{decoration}.webp").open("rb") as picture:
            design.image.save(f"{decoration}.webp", File(picture), save=False)
        design.save()
        if can_recolour:
            design.customisations.add(_colour_question())
        created += 1
    return created


def _colour_question() -> Customisation:
    ask, is_new = Customisation.objects.get_or_create(
        name_en="Colour of the design",
        defaults={"name_bn": "ডিজাইনের রং", "required": True},
    )
    if is_new:
        for position, (en, bn, colour) in enumerate(COLOURS):
            Choice.objects.create(
                customisation=ask, name_en=en, name_bn=bn, colour=colour, position=position
            )
    return ask
