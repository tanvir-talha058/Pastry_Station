from math import asin, cos, radians, sin, sqrt

from .models import Hub, PickupPoint


def distance_km(a, b) -> float:
    """Straight-line distance between two places that have coordinates."""
    lat_a, lon_a, lat_b, lon_b = (
        radians(float(x)) for x in (a.latitude, a.longitude, b.latitude, b.longitude)
    )
    h = sin((lat_b - lat_a) / 2) ** 2 + cos(lat_a) * cos(lat_b) * sin((lon_b - lon_a) / 2) ** 2
    return 2 * 6371 * asin(sqrt(h))


def vendor_for(place) -> Hub | None:
    """The vendor that makes orders for this place: the nearest open one in the same city."""
    if place.hub and place.hub.is_active:
        return place.hub
    if isinstance(place, PickupPoint):
        return None
    vendors = list(Hub.objects.filter(city_id=place.city_id, is_active=True))
    if len(vendors) == 1:
        return vendors[0]
    if not place.has_coordinates:
        return None
    return min(
        (vendor for vendor in vendors if vendor.has_coordinates),
        key=lambda vendor: distance_km(place, vendor),
        default=None,
    )
