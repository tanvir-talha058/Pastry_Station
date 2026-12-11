from decimal import Decimal

import pytest
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.urls import reverse
from django_otp import DEVICE_ID_SESSION_KEY
from django_otp.plugins.otp_totp.models import TOTPDevice

from apps.accounts.models import StaffScope
from apps.accounts.roles import Role
from apps.accounts.tests.factories import StaffFactory
from apps.core.models import City, Hub, Zone
from apps.core.routing import vendor_for
from apps.core.tests.factories import HubFactory, PickupPointFactory, ZoneFactory
from apps.orders.forms import CheckoutForm
from apps.orders.models import Order
from apps.orders.services import SlotUnavailable, change_status

from .test_shop import add, details, order_now

pytestmark = pytest.mark.django_db

NORTH = {"latitude": Decimal("23.87"), "longitude": Decimal("90.38")}
SOUTH = {"latitude": Decimal("23.74"), "longitude": Decimal("90.37")}


@pytest.fixture
def vendors(db):
    """Dhaka with two vendors: one by Uttara in the north, one by Dhanmondi in the south."""
    call_command("seed_reference_data")
    city = City.objects.get(slug="dhaka")
    Hub.objects.filter(slug="dhaka-hub").update(**NORTH)
    south = HubFactory(city=city, name="South", **SOUTH)
    return Hub.objects.get(slug="dhaka-hub"), south


def zone(name):
    return Zone.objects.get(name_en=name)


def test_nearest_vendor_gets_the_location(vendors):
    north, south = vendors
    assert vendor_for(zone("Uttara")) == north
    assert vendor_for(zone("Dhanmondi")) == south


def test_closing_a_vendor_passes_its_locations_to_the_next_nearest(vendors):
    north, south = vendors
    Hub.objects.filter(pk=south.pk).update(is_active=False)
    assert vendor_for(zone("Dhanmondi")) == north
    Hub.objects.filter(pk=north.pk).update(is_active=False)
    assert vendor_for(zone("Dhanmondi")) is None


def test_vendor_in_another_city_is_never_used(vendors):
    HubFactory(**{k: getattr(zone("Dhanmondi"), k) for k in ("latitude", "longitude")})
    assert vendor_for(zone("Dhanmondi")) == vendors[1]


def test_a_pinned_vendor_wins_until_it_closes(vendors):
    north, south = vendors
    place = zone("Dhanmondi")
    place.hub = north
    assert vendor_for(place) == north
    north.is_active = False
    north.save()
    place.refresh_from_db(fields=["hub"])
    place.hub = Hub.objects.get(pk=north.pk)
    assert vendor_for(place) == south


def test_only_vendor_in_a_city_needs_no_coordinates():
    place = ZoneFactory(hub=None)
    hub = HubFactory(city=place.city)
    assert vendor_for(place) == hub
    HubFactory(city=place.city)
    assert vendor_for(place) is None  # two vendors, and no way to tell which is nearer


def test_vendor_without_coordinates_is_passed_over(vendors):
    Hub.objects.filter(pk=vendors[1].pk).update(latitude=None, longitude=None)
    assert vendor_for(zone("Dhanmondi")) == vendors[0]


def test_collection_uses_its_own_vendor(vendors):
    point = PickupPointFactory(city=vendors[1].city, hub=vendors[1])
    assert vendor_for(point) == vendors[1]


def test_half_a_coordinate_is_refused(vendors):
    vendors[0].longitude = None
    with pytest.raises(ValidationError):
        vendors[0].full_clean()


def test_order_goes_to_the_nearest_vendor(vendors, client):
    add(client)
    place = f"zone:{zone('Dhanmondi').pk}"
    client.post(reverse("checkout"), details(place=place))
    order = Order.objects.get()
    assert order.hub == vendors[1]
    assert order.slot_day.hub == vendors[1]
    assert "South" in client.get(order.get_absolute_url()).text


def test_place_with_no_vendor_is_not_offered(vendors, client):
    Hub.objects.update(is_active=False)
    add(client)
    assert "Dhanmondi" not in client.get(reverse("checkout")).text
    with pytest.raises(SlotUnavailable):
        order_now()


def divisions():
    return {division["name"]: division for division in CheckoutForm().divisions()}


def test_checkout_offers_every_division_and_opens_only_the_served(vendors, client):
    assert len(divisions()) == 8
    assert sum(len(d["districts"]) for d in divisions().values()) == 64
    assert [name for name, d in divisions().items() if d["is_open"]] == ["Dhaka"]
    districts = {d["name"]: d["is_open"] for d in divisions()["Dhaka"]["districts"]}
    assert [name for name, is_open in districts.items() if is_open] == ["Dhaka", "Tangail"]
    add(client)
    html = client.get(reverse("checkout")).text
    for wanted in ('id="division"', 'id="district"', "Sylhet (coming soon)", "Gulshan"):
        assert wanted in html
    assert "সিলেট" in client.get("/bn/checkout/").text


def test_a_district_opens_once_it_has_a_vendor_and_an_area(vendors):
    sylhet = City.objects.get(slug="sylhet")
    ZoneFactory(city=sylhet, hub=HubFactory(city=sylhet))
    assert not divisions()["Sylhet"]["is_open"]
    City.objects.filter(pk=sylhet.pk).update(is_active=True)
    assert divisions()["Sylhet"]["is_open"]


def test_rejected_checkout_keeps_the_chosen_area(vendors, client):
    add(client)
    place = f"zone:{zone('Dhanmondi').pk}"
    html = client.post(reverse("checkout"), details(place=place, name="")).text
    assert f'value="{place}" selected' in html


def sign_in_vendor(client, hub):
    user = StaffFactory()
    user.groups.add(Group.objects.get(name=Role.VENDOR))
    StaffScope.objects.create(user=user).hubs.add(hub)
    client.force_login(user)
    device = TOTPDevice.objects.create(user=user, confirmed=True)
    session = client.session
    session[DEVICE_ID_SESSION_KEY] = device.persistent_id
    session.save()


def test_vendor_sees_and_changes_only_its_own_orders(vendors, client):
    north, south = vendors
    mine, other = order_now(place=zone("Dhanmondi")), order_now(place=zone("Uttara"))
    sign_in_vendor(client, south)
    url = reverse("admin:orders_order_changelist")
    html = client.get(url).text
    assert mine.number in html
    assert other.number not in html
    assert str(north) not in html
    assert client.get(reverse("admin:orders_order_change", args=[other.pk])).status_code == 302
    for order in (mine, other):
        client.post(url, {"action": "confirm", "_selected_action": [order.pk]})
        order.refresh_from_db()
    assert (mine.status, other.status) == ("confirmed", "received")
    assert client.get(reverse("admin:core_hub_changelist")).status_code == 403


def test_head_office_sees_orders_of_closed_vendors(vendors, admin_client):
    order = order_now()
    change_status(order, Order.Status.CONFIRMED)
    Hub.objects.update(is_active=False)
    assert order.number in admin_client.get(reverse("admin:orders_order_changelist")).text
