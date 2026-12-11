from django.db.models import Q, QuerySet

from apps.core.models import City, Hub

from .models import StaffScope


def _scope_for(user) -> StaffScope | None:
    if not (user.is_staff and user.is_active):
        return None
    if user.is_superuser:
        return StaffScope(user=user, all_locations=True)
    return StaffScope.objects.filter(user=user).first()


def scoped_hubs(user) -> QuerySet[Hub]:
    """Active hubs this staff user may work with."""
    scope = _scope_for(user)
    if scope is None:
        return Hub.objects.none()
    hubs = Hub.objects.filter(is_active=True, city__is_active=True)
    if scope.all_locations:
        return hubs
    return hubs.filter(Q(pk__in=scope.hubs.values("pk")) | Q(city_id__in=scope.cities.values("pk")))


def scoped_cities(user) -> QuerySet[City]:
    """Active cities in scope, including the city of any hub the user is assigned to."""
    scope = _scope_for(user)
    if scope is None:
        return City.objects.none()
    cities = City.objects.filter(is_active=True)
    if scope.all_locations:
        return cities
    return cities.filter(
        Q(pk__in=scope.cities.values("pk")) | Q(pk__in=scoped_hubs(user).values("city_id"))
    )
