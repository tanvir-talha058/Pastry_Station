import pytest
from django.contrib.auth.models import AnonymousUser, Group
from django.core.management import call_command

from apps.accounts.models import StaffScope
from apps.accounts.roles import Role, ensure_role_groups, user_has_role
from apps.accounts.selectors import scoped_cities, scoped_hubs
from apps.accounts.tests.factories import StaffFactory, UserFactory
from apps.core.tests.factories import CityFactory, HubFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def dhaka_hub():
    return HubFactory(city__name="Dhaka")


@pytest.fixture
def tangail_hub():
    return HubFactory(city__name="Tangail")


def scoped_staff(*, cities=(), hubs=(), all_locations=False, **kwargs):
    user = StaffFactory(**kwargs)
    scope = StaffScope.objects.create(user=user, all_locations=all_locations)
    scope.cities.set(cities)
    scope.hubs.set(hubs)
    return user


def test_role_groups_exist_after_migrate():
    assert len(Role.values) == 8
    assert set(Role.values) <= set(Group.objects.values_list("name", flat=True))


def test_ensure_role_groups_idempotent():
    ensure_role_groups()
    call_command("setup_roles")
    assert Group.objects.filter(name__in=Role.values).count() == 8


def test_ensure_role_groups_restores_missing_group():
    Group.objects.filter(name=Role.RIDER).delete()
    ensure_role_groups()
    assert Group.objects.filter(name=Role.RIDER).exists()


def test_user_has_role():
    user = StaffFactory()
    user.groups.add(Group.objects.get(name=Role.CUSTOMER_SERVICE))
    assert user_has_role(user, Role.CUSTOMER_SERVICE)
    assert not user_has_role(user, Role.MANAGER)
    assert not user_has_role(AnonymousUser(), Role.MANAGER)


def test_customer_in_role_group_has_no_role():
    user = UserFactory()
    user.groups.add(Group.objects.get(name=Role.MANAGER))
    assert not user_has_role(user, Role.MANAGER)


def test_hub_scoped_user_sees_only_that_hub(dhaka_hub):
    HubFactory(city=dhaka_hub.city)
    user = scoped_staff(hubs=[dhaka_hub])
    assert list(scoped_hubs(user)) == [dhaka_hub]
    assert list(scoped_cities(user)) == [dhaka_hub.city]


def test_tangail_city_scope_excludes_dhaka_hubs(dhaka_hub, tangail_hub):
    user = scoped_staff(cities=[tangail_hub.city])
    assert list(scoped_hubs(user)) == [tangail_hub]
    assert list(scoped_cities(user)) == [tangail_hub.city]


def test_overlapping_scope_has_no_duplicates(dhaka_hub):
    other = HubFactory(city=dhaka_hub.city)
    user = scoped_staff(cities=[dhaka_hub.city], hubs=[dhaka_hub, other])
    assert scoped_hubs(user).count() == 2
    assert scoped_cities(user).count() == 1


def test_superuser_and_all_locations_see_everything(dhaka_hub, tangail_hub):
    for user in (StaffFactory(is_superuser=True), scoped_staff(all_locations=True)):
        assert set(scoped_hubs(user)) == {dhaka_hub, tangail_hub}
        assert scoped_cities(user).count() == 2


def test_customer_sees_no_hubs(dhaka_hub):
    customer = UserFactory()
    StaffScope.objects.create(user=customer, all_locations=True)
    for user in (customer, StaffFactory(), AnonymousUser()):
        assert not scoped_hubs(user).exists()
        assert not scoped_cities(user).exists()


def test_deactivated_staff_see_nothing(dhaka_hub):
    assert not scoped_hubs(scoped_staff(all_locations=True, is_active=False)).exists()


def test_inactive_hubs_and_cities_excluded(dhaka_hub):
    HubFactory(city=dhaka_hub.city, is_active=False)
    closed_city_hub = HubFactory(city=CityFactory(is_active=False))
    user = scoped_staff(
        cities=[dhaka_hub.city, closed_city_hub.city], hubs=[dhaka_hub, closed_city_hub]
    )
    assert list(scoped_hubs(user)) == [dhaka_hub]
    assert list(scoped_cities(user)) == [dhaka_hub.city]
