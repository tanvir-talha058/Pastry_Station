from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.urls import reverse
from django.utils import translation

from apps.core.tests.factories import CityFactory, HubFactory, PickupPointFactory, ZoneFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def dhaka():
    return CityFactory(name="Dhaka")


@pytest.fixture
def tangail_hub():
    return HubFactory(city__name="Tangail")


def test_matching_hub_is_valid():
    ZoneFactory().full_clean()
    PickupPointFactory().full_clean()


def test_zone_hub_must_be_in_same_city(dhaka, tangail_hub):
    with pytest.raises(ValidationError) as exc:
        ZoneFactory.build(city=dhaka, hub=tangail_hub).full_clean()
    assert "hub" in exc.value.message_dict


def test_pickup_point_hub_must_be_in_same_city(dhaka, tangail_hub):
    with pytest.raises(ValidationError) as exc:
        PickupPointFactory.build(city=dhaka, hub=tangail_hub).full_clean()
    assert "hub" in exc.value.message_dict


def test_hub_cannot_change_city_while_zones_use_it(dhaka):
    zone = ZoneFactory()
    zone.hub.city = dhaka
    with pytest.raises(ValidationError) as exc:
        zone.hub.full_clean()
    assert "city" in exc.value.message_dict


def test_delivery_fee_cannot_be_negative():
    zone = ZoneFactory()
    zone.delivery_fee = Decimal("-1")
    with pytest.raises(ValidationError):
        zone.full_clean()


def test_database_rejects_negative_fee():
    with pytest.raises(IntegrityError):
        ZoneFactory(delivery_fee=Decimal("-1"))


def test_zone_name_unique_within_city():
    zone = ZoneFactory()
    with pytest.raises(IntegrityError):
        ZoneFactory(city=zone.city, name=zone.name)


def test_city_name_translations():
    city = CityFactory(name="Dhaka", name_bn="ঢাকা")
    city.refresh_from_db()
    assert city.name == "Dhaka"
    with translation.override("bn"):
        assert city.name == "ঢাকা"


def test_missing_bangla_name_falls_back_to_english():
    city = CityFactory(name="Dhaka")
    with translation.override("bn"):
        assert city.name == "Dhaka"


@pytest.mark.parametrize("model", ["city", "hub", "zone", "pickuppoint", "sitesetting"])
def test_admin_add_pages_render(admin_client, model):
    assert admin_client.get(reverse(f"admin:core_{model}_add")).status_code == 200
    assert admin_client.get(reverse(f"admin:core_{model}_changelist")).status_code == 200
