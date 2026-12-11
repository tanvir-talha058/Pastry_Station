from typing import Any

from django.core.cache import cache
from django.db import transaction
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from .models import SiteSetting

_TIMEOUT = 300


def _cache_key(key: str) -> str:
    return f"sitesetting:{key}"


def get_setting(key: str, default: Any = None) -> Any:
    # Stored wrapped in a list so a setting whose value is None still counts as a hit.
    cached = cache.get(_cache_key(key))
    if cached is None:
        values = SiteSetting.objects.filter(key=key).values_list("value", flat=True)
        cached = list(values)
        if cached:
            cache.set(_cache_key(key), cached, _TIMEOUT)
    return cached[0] if cached else default


@receiver([post_save, post_delete], sender=SiteSetting)
def _invalidate(sender, instance, **kwargs):
    key = _cache_key(instance.key)
    cache.delete(key)
    # Again after commit, in case another request re-cached the old row meanwhile.
    transaction.on_commit(lambda: cache.delete(key))
