from django.db.models import QuerySet

from .models import City


def active_cities() -> QuerySet[City]:
    return City.objects.filter(is_active=True)
