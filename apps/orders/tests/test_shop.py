import threading
from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.management import call_command
from django.db import connection
from django.urls import reverse
from django.utils import timezone

from apps.catalogue.models import Product, Variant
from apps.core.models import AuditLog, City, PickupPoint, Zone
from apps.orders.models import Order
from apps.orders.services import Line, SlotUnavailable, change_status, place_order
from apps.scheduling.models import DeliverySlot, SlotDay

pytestmark = pytest.mark.django_db


@pytest.fixture
def shop(db):
    call_command("seed_reference_data")


def whole():
    return Variant.objects.get(product__slug="premium-coconut", name_en="1 lb cake")


def day(days=3):
    return timezone.localdate() + timedelta(days=days)


def add(client, **extra):
    return client.post(reverse("basket"), {"variant": whole().pk, "quantity": 1, **extra})


def details(**change):
    zone = Zone.objects.get(name_en="Gulshan")
    return {
        "place": f"zone:{zone.pk}",
        "date": day().isoformat(),
        "slot": DeliverySlot.objects.first().pk,
        "name": "Rahim",
        "phone": "01712345678",
        "address": "House 1, Road 2",
        "expected_total": "1100.00",
        **change,
    }


def order_now(key=None, **change):
    import uuid

    values = {
        "lines": [Line("a", whole(), 1, "")],
        "place": Zone.objects.get(name_en="Gulshan"),
        "slot": DeliverySlot.objects.first(),
        "date": day(),
        "name": "Rahim",
        "phone": "+8801712345678",
        "address": "House 1",
        "note": "",
        "checkout_key": key or uuid.uuid4(),
        "expected_total": Decimal("1100"),
    }
    return place_order(**{**values, **change})


def test_seed_is_idempotent_and_uses_the_brd_prices(shop):
    call_command("seed_reference_data")
    assert Product.objects.count() == 10
    assert Variant.objects.count() == 30
    assert whole().price == 1000


def test_home_lists_every_cake_and_hides_retired_ones(shop, client):
    Product.objects.filter(slug="vanilla").update(is_active=False)
    html = client.get("/").text
    assert reverse("product", args=["premium-coconut"]) in html
    assert reverse("product", args=["vanilla"]) not in html
    assert client.get(reverse("product", args=["vanilla"])).status_code == 404


def test_anyone_can_order_without_an_account(shop, client):
    add(client, message="Shubho")
    response = client.post(reverse("checkout"), details())
    order = Order.objects.get()
    assert response.url == reverse("order", args=[order.token])
    assert (order.status, order.phone, order.total) == ("received", "+8801712345678", 1100)
    assert order.items.get().message == "Shubho"
    assert order.history.count() == 1
    assert order.number in client.get(response.url).text
    assert client.get(reverse("checkout")).status_code == 302  # the basket is now empty


def test_bangla_order(shop, client):
    add(client)
    response = client.post("/bn/checkout/", details(phone="০১৭১২৩৪৫৬৭৮"))
    assert response.url.startswith("/bn/order/")
    assert client.get(response.url).status_code == 200


def test_collection_is_free_and_needs_no_address(shop, client):
    add(client)
    point = PickupPoint.objects.get(city__slug="dhaka")
    data = details(place=f"pickup:{point.pk}", address="", expected_total="1000.00")
    client.post(reverse("checkout"), data)
    assert Order.objects.get().total == 1000


@pytest.mark.parametrize(
    "change",
    [
        {"name": ""},
        {"phone": "12345"},
        {"address": " "},
        {"place": "zone:9999"},
        {"place": "x"},
        {"date": "2020-01-01"},
        {"slot": "9999"},
        {"slot": ""},
        {"expected_total": "1.00"},
        {"expected_total": "NaN"},
        {"expected_total": ""},
    ],
)
def test_bad_details_do_not_make_an_order(shop, client, change):
    add(client)
    response = client.post(reverse("checkout"), details(**change))
    assert response.status_code == 200
    assert "error" in response.text
    assert not Order.objects.exists()


@pytest.mark.parametrize("model", [Zone, City])
def test_closed_place_is_refused(shop, client, model):
    add(client)
    data = details()
    model.objects.update(is_active=False)
    client.post(reverse("checkout"), data)
    assert not Order.objects.exists()


def test_too_soon_for_the_lead_time_is_refused(shop):
    Product.objects.update(lead_time_hours=24 * 10)
    with pytest.raises(SlotUnavailable):
        order_now()


def test_full_and_closed_slots_are_refused_and_cancelling_frees_one(shop):
    DeliverySlot.objects.update(capacity=1)
    first = order_now()
    with pytest.raises(SlotUnavailable):
        order_now()
    change_status(first, Order.Status.CANCELLED)
    order_now()
    SlotDay.objects.update(capacity=0)
    with pytest.raises(SlotUnavailable):
        order_now()


def test_slots_list_marks_full_ones(shop, client):
    DeliverySlot.objects.update(capacity=0)
    add(client)
    data = details()
    html = client.get(reverse("slots"), {"place": data["place"], "date": data["date"]}).text
    assert "disabled" in html
    assert "1100.00" in html


def test_price_change_does_not_alter_an_order(shop):
    order = order_now()
    Variant.objects.update(price=5)
    order.refresh_from_db()
    assert order.total == 1100
    assert order.items.get().unit_price == 1000


def test_submitting_twice_makes_one_order(shop):
    import uuid

    key = uuid.uuid4()
    assert order_now(key) == order_now(key)
    assert Order.objects.count() == 1


@pytest.mark.parametrize("qty", ["0", "-1", "999", "x", ""])
def test_bad_quantity_is_not_added(shop, client, qty):
    add(client, quantity=qty)
    assert client.get(reverse("checkout")).status_code == 302


def test_basket_quantity_and_remove(shop, client):
    add(client)
    add(client)
    (line,) = client.session["basket"]
    assert line["quantity"] == 2
    client.post(reverse("basket-line", args=[line["key"]]), {"quantity": 3})
    assert "3,000" in client.get(reverse("basket")).text
    client.post(reverse("basket-line", args=[line["key"]]), {"quantity": 0})
    assert client.session["basket"] == []


def test_retired_cake_leaves_the_basket(shop, client):
    add(client)
    Variant.objects.update(is_active=False)
    assert client.get(reverse("basket")).status_code == 200
    assert client.get(reverse("checkout")).status_code == 302


def test_unknown_order_link(client):
    assert client.get("/order/00000000-0000-0000-0000-000000000000/").status_code == 404


def test_shop_confirms_an_order_in_the_admin(shop, admin_client):
    order = order_now()
    url = reverse("admin:orders_order_changelist")
    assert order.number in admin_client.get(url).text
    admin_client.post(url, {"action": "confirm", "_selected_action": [order.pk]})
    order.refresh_from_db()
    assert order.status == "confirmed"
    assert order.history.count() == 2
    assert AuditLog.objects.filter(action="order.status").count() == 1
    detail = reverse("admin:orders_order_change", args=[order.pk])
    assert "+8801712345678" in admin_client.get(detail).text


def test_shop_moves_an_order_on_from_its_own_page(shop, admin_client):
    order = order_now()
    url = reverse("admin:orders_order_change", args=[order.pk])
    inline = {"items-TOTAL_FORMS": "1", "items-INITIAL_FORMS": "1"}
    inline |= {"items-0-id": order.items.get().pk, "items-0-order": order.pk}
    assert "Confirm order" in admin_client.get(url).text
    for status in ("confirmed", "cancelled"):
        data = {**inline, f"_status_{status}": "x"}
        assert admin_client.post(url, data).status_code == 302
        order.refresh_from_db()
        assert order.status == status
    html = admin_client.get(url).text
    assert "Confirm order" not in html and "Cancel order" not in html
    assert AuditLog.objects.filter(action="order.status").count() == 2


def test_cancelled_order_stays_cancelled(shop):
    order = order_now()
    change_status(order, Order.Status.CANCELLED)
    with pytest.raises(ValueError):
        change_status(order, Order.Status.CONFIRMED)


@pytest.mark.django_db(transaction=True)
def test_last_place_in_a_slot_sells_once():
    """U04"""
    call_command("seed_reference_data")
    DeliverySlot.objects.update(capacity=1)
    results = []
    gate = threading.Barrier(5)

    def buy():
        try:
            gate.wait()
            order_now()
            results.append("ok")
        except SlotUnavailable:
            results.append("full")
        finally:
            connection.close()

    threads = [threading.Thread(target=buy) for _ in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(results) == ["full"] * 4 + ["ok"]
