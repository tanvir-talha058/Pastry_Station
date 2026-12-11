"""Photos customers send to go on their cake."""

import uuid
from datetime import timedelta
from decimal import Decimal

from django.core.files.storage import default_storage
from django.utils import timezone

from apps.core.photos import shrink
from apps.core.settings_service import get_setting

FOLDER = "customers"


def photo_price() -> Decimal | None:
    """What a photo adds to a cake, or None when they are not offered."""
    if not get_setting("photo_cake_enabled", False):
        return None
    return Decimal(str(get_setting("photo_cake_price", 0)))


def keep(upload) -> str:
    """Save an uploaded photo under a name nobody can guess."""
    return default_storage.save(f"{FOLDER}/{uuid.uuid4().hex}.webp", shrink(upload))


def is_kept(name) -> bool:
    return name.startswith(f"{FOLDER}/") and default_storage.exists(name)


def sweep() -> int:
    """Delete photos that were never ordered."""
    from .models import OrderItem

    if not default_storage.exists(FOLDER):
        return 0
    ordered = set(OrderItem.objects.exclude(photo="").values_list("photo", flat=True))
    old = timezone.now() - timedelta(days=30)
    names = [f"{FOLDER}/{name}" for name in default_storage.listdir(FOLDER)[1]]
    unwanted = [
        name
        for name in names
        if name not in ordered and default_storage.get_modified_time(name) < old
    ]
    for name in unwanted:
        default_storage.delete(name)
    return len(unwanted)
