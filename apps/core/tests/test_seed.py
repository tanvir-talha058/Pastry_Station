from decimal import Decimal

import pytest
from django.core.management import call_command
from django.utils import translation

from apps.accounts.selectors import scoped_cities
from apps.accounts.tests.factories import StaffFactory
from apps.core.models import City, Hub, PickupPoint, SiteSetting, Zone
from apps.core.seed import seed_reference_data
from apps.core.settings_service import get_setting

pytestmark = pytest.mark.django_db
MODELS = (City, Hub, Zone, PickupPoint, SiteSetting)


def row_counts():
    return [model.objects.count() for model in MODELS]


def test_seed_creates_both_cities_with_hubs():
    created = seed_reference_data()
    assert created == {
        "City": 64,
        "Hub": 2,
        "Zone": 5,
        "PickupPoint": 2,
        "SiteSetting": 17,
        "Page": 3,
    }
    active = City.objects.filter(is_active=True)
    assert set(active.values_list("slug", flat=True)) == {"dhaka", "tangail"}
    assert Hub.objects.get(slug="tangail-hub").city.slug == "tangail"
    assert PickupPoint.objects.get(city__slug="dhaka").name == "Dhaka Outlet"
    assert get_setting("slot_hold_minutes") == 15
    assert get_setting("cod_enabled") is False
    with translation.override("bn"):
        assert City.objects.get(slug="dhaka").name == "ঢাকা"


def test_seeded_rows_are_valid():
    seed_reference_data()
    for model in MODELS:
        for row in model.objects.all():
            row.full_clean()


def test_seed_is_idempotent():
    seed_reference_data()
    before = row_counts()
    assert set(seed_reference_data().values()) == {0}
    assert row_counts() == before


def test_seed_is_idempotent_whatever_language_is_active():
    seed_reference_data()
    before = row_counts()
    with translation.override("bn"):
        seed_reference_data()
    assert row_counts() == before


def test_seed_does_not_overwrite_admin_edits():
    seed_reference_data()
    Zone.objects.filter(name="Gulshan").update(delivery_fee=Decimal("150.00"))
    City.objects.filter(slug="dhaka").update(name_bn="ঢাকা শহর")
    call_command("seed_reference_data")
    assert Zone.objects.get(name="Gulshan").delivery_fee == Decimal("150.00")
    assert City.objects.get(slug="dhaka").name_bn == "ঢাকা শহর"


def test_new_city_is_pure_configuration():
    """U16: a new city needs rows, not code."""
    seed_reference_data()
    city = City.objects.get(slug="chattogram")
    city.is_active = True
    city.save()
    hub = Hub.objects.create(city=city, name="Chattogram Hub", slug="chattogram-hub")
    zone = Zone.objects.create(city=city, hub=hub, name="Agrabad", delivery_fee=Decimal("80"))
    PickupPoint.objects.create(city=city, hub=hub, name="Chattogram Outlet")
    zone.full_clean()
    assert city in scoped_cities(StaffFactory(is_superuser=True))


def test_new_city_appears_on_the_storefront(client):
    City.objects.create(name="Chattogram", slug="chattogram")
    assert "Chattogram" in client.get("/").text
