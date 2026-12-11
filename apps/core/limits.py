from django.core.cache import cache


def allow(key: str, limit: int, seconds: int) -> bool:
    """Count one more try. False once there have been more than `limit` in that time."""
    key = f"limit:{key}"
    cache.add(key, 0, seconds)
    try:
        return cache.incr(key) <= limit
    except ValueError:  # It expired in between.
        cache.set(key, 1, seconds)
        return True
