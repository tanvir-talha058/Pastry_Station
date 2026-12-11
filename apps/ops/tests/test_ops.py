from datetime import timedelta

import pytest
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone
from django_otp import DEVICE_ID_SESSION_KEY
from django_otp.plugins.otp_totp.models import TOTPDevice

from apps.accounts.models import StaffScope
from apps.accounts.roles import Role
from apps.accounts.tests.factories import StaffFactory
from apps.core.models import AuditLog
from apps.core.tests.factories import HubFactory
from apps.ops import selectors
from apps.orders.models import Order
from apps.orders.services import allowed_statuses, change_status
from apps.orders.tests.test_shop import order_now
from apps.payments.models import Payment, VendorPayment

pytestmark = pytest.mark.django_db

Status = Order.Status
BOARD = "/ops/"


@pytest.fixture
def order(db):
    call_command("seed_reference_data")
    return order_now()


def sign_in(client, role, hub=None, verified=True):
    user = StaffFactory()
    user.groups.add(Group.objects.get(name=role))
    scope = StaffScope.objects.create(user=user)
    if hub:
        scope.hubs.add(hub)
    client.force_login(user)
    if verified:
        device = TOTPDevice.objects.create(user=user, name="test", confirmed=True)
        session = client.session
        session[DEVICE_ID_SESSION_KEY] = device.persistent_id
        session.save()
    return user


def move(client, order, status):
    return client.post(reverse("ops:move", args=[order.pk]), {"status": status})


def to(order, *statuses):
    for status in statuses:
        order = change_status(order, status)
    return order


def test_strangers_and_staff_without_an_authenticator_are_sent_to_sign_in(order, client):
    for url in (BOARD, "/ops/pulse/", "/ops/sales/", reverse("ops:order", args=[order.pk])):
        assert client.get(url).url.startswith(reverse("admin:login"))
    sign_in(client, Role.VENDOR, order.hub, verified=False)
    assert client.get(BOARD).url.startswith(reverse("admin:login"))
    assert move(client, order, "confirmed").status_code == 302
    order.refresh_from_db()
    assert order.status == Status.RECEIVED


def test_staff_who_do_not_handle_orders_are_kept_out(order, client):
    user = sign_in(client, Role.VENDOR, order.hub)
    user.groups.clear()
    assert client.get(BOARD).status_code == 403


def test_vendor_runs_its_own_orders_from_start_to_finish(order, client):
    sign_in(client, Role.VENDOR, order.hub)
    assert order.number in client.get(BOARD).text
    for status in ("confirmed", "baking", "ready", "on_the_way", "completed"):
        assert move(client, order, status).status_code == 200
    order.refresh_from_db()
    assert order.status == Status.COMPLETED
    assert allowed_statuses(order) == set()


def test_vendor_cannot_reach_another_vendors_orders(order, client):
    sign_in(client, Role.VENDOR, HubFactory(city=order.hub.city))
    assert order.number not in client.get(BOARD).text
    assert order.number not in client.get(BOARD, {"vendor": order.hub_id}).text
    assert client.get(reverse("ops:order", args=[order.pk])).status_code == 404
    assert move(client, order, "confirmed").status_code == 404


def test_baker_bakes_but_does_not_see_the_customer(order, client):
    sign_in(client, Role.PRODUCTION, order.hub)
    assert order.number not in client.get(BOARD).text
    assert move(client, order, "confirmed").status_code == 404
    to(order, Status.CONFIRMED)
    for url in (BOARD, reverse("ops:order", args=[order.pk])):
        html = client.get(url).text
        assert order.number in html
        assert "Rahim" not in html and "1712345678" not in html and "House 1" not in html
    assert order.number not in client.get(BOARD, {"q": "Rahim"}).text
    assert move(client, order, "cancelled").status_code == 409
    assert move(client, order, "baking").status_code == 200
    assert move(client, order, "ready").status_code == 200
    assert move(client, order, "on_the_way").status_code == 409
    assert client.get("/ops/sales/").status_code == 403


@pytest.mark.parametrize("status", ["completed", "received", "nonsense", ""])
def test_impossible_moves_are_refused(order, client, status):
    sign_in(client, Role.VENDOR, order.hub)
    assert move(client, order, status).status_code == 409


def test_a_move_can_be_undone_where_there_is_a_way_back(order, client):
    sign_in(client, Role.VENDOR, order.hub)
    assert move(client, order, "confirmed").json()["undo"] is None
    assert move(client, order, "baking").json()["undo"] == "confirmed"


def test_collected_orders_are_never_sent_out():
    order = Order(status=Status.READY, is_pickup=True)
    assert Status.ON_THE_WAY not in allowed_statuses(order)
    order.is_pickup = False
    assert Status.COMPLETED not in allowed_statuses(order)


def test_board_filters_by_day_and_search(order, client):
    sign_in(client, Role.VENDOR, order.hub)
    today = timezone.localdate().isoformat()
    for query, found in (
        ({"day": order.date.isoformat()}, True),
        ({"day": today}, False),
        ({"q": "rahim"}, True),
        ({"q": order.number}, True),
        ({"q": "01712345678"}, True),
        ({"q": "nobody"}, False),
        ({"day": "2026-13-45", "vendor": "x"}, True),
    ):
        assert (order.number in client.get(BOARD, query).text) is found, query


def test_htmx_gets_the_part_and_going_back_gets_the_whole(order, client):
    sign_in(client, Role.VENDOR, order.hub)
    part = client.get(BOARD, headers={"HX-Request": "true"}).text
    assert "<html" not in part and order.number in part
    whole = client.get(
        BOARD, headers={"HX-Request": "true", "HX-History-Restore-Request": "true"}
    ).text
    assert "<html" in whole


def test_pulse_changes_when_an_order_moves(order, client):
    sign_in(client, Role.VENDOR, order.hub)
    before = client.get("/ops/pulse/").json()
    to(order, Status.CONFIRMED)
    assert client.get("/ops/pulse/").json() != before


def test_order_past_its_start_is_late_until_made(order, admin_user):
    Order.objects.update(date=timezone.localdate() - timedelta(days=1))
    order.refresh_from_db()
    assert selectors.dress(order, admin_user, timezone.now()).is_late
    order.status = Status.COMPLETED
    assert not selectors.dress(order, admin_user, timezone.now()).is_late


def test_sales_leave_out_cancelled_orders(order, admin_client, admin_user):
    to(order_now(), Status.CANCELLED)
    figures = selectors.sales(admin_user, 7)
    assert figures["total"] == {"orders": 1, "sales": 1100}
    assert len(figures["chart"]) == 7
    assert figures["chart"][-1]["orders"] == 1
    assert admin_client.get("/ops/sales/", {"days": "7"}).status_code == 200


def test_admin_front_page_links_to_the_board(order, admin_client):
    assert BOARD in admin_client.get(reverse("admin:index")).text


def test_slots_show_for_the_only_vendor_on_a_day(order, admin_user):
    slots = selectors.board(admin_user, day=order.date)["slots"]
    assert slots[0]["taken"] == 1


def test_board_reads_in_bangla(order, client):
    sign_in(client, Role.VENDOR, order.hub)
    assert "অর্ডার" in client.get("/bn/ops/").text


def pay(order, amount, status="paid"):
    return Payment.objects.create(
        order=order, amount=amount, method="bkash", status=status, paid_at=timezone.now()
    )


def test_money_adds_up(order, client):
    sign_in(client, Role.VENDOR, order.hub)
    pay(order, 300)
    pay(order, 200)
    pay(order, 400, status="failed")
    html = client.get("/ops/money/").text
    for wanted in ("৳1,100", "৳500", "৳600", "bKash"):
        assert wanted in html
    assert "৳600" in client.get("/ops/overview/").text
    assert "৳600" in client.get(BOARD).text
    pay(order, 600)
    assert "Every order is paid for" in client.get("/ops/money/").text


def test_vendor_sees_only_its_own_money(order, client):
    sign_in(client, Role.VENDOR, HubFactory(city=order.hub.city))
    pay(order, 300)
    for query in ({}, {"vendor": order.hub_id}, {"file": "owing"}, {"file": "payments"}):
        html = client.get("/ops/money/", query).text
        assert order.number not in html and "1,100" not in html and "৳300" not in html


def test_cancelled_order_that_was_paid_for_is_pointed_out(order, client):
    sign_in(client, Role.VENDOR, order.hub)
    pay(order, 300)
    to(order, Status.CANCELLED)
    html = client.get("/ops/money/").text
    assert "Cancelled, but paid for" in html and "Every order is paid for" in html


def test_baker_gets_the_baking_list_and_no_money(order, client):
    sign_in(client, Role.PRODUCTION, order.hub)
    day = {"day": order.date.isoformat()}
    assert order.number not in client.get("/ops/baking/", day).text
    to(order, Status.CONFIRMED)
    assert order.number in client.get("/ops/baking/", day).text
    for url in ("/ops/overview/", f"/ops/baking/?day={order.date.isoformat()}", BOARD):
        html = client.get(url).text
        assert order.number in html
        assert "৳" not in html and "Rahim" not in html
    assert client.get("/ops/money/").status_code == 403
    assert client.get("/ops/money/", {"file": "payments"}).status_code == 403


@pytest.mark.parametrize("url", ["/ops/overview/", "/ops/baking/", "/ops/money/"])
def test_new_screens_need_signing_in(order, client, url):
    assert client.get(url).url.startswith(reverse("admin:login"))
    sign_in(client, Role.VENDOR, order.hub)
    assert client.get("/bn" + url).status_code == 200


def test_download_cannot_carry_a_formula(order, client):
    Order.objects.update(name='=HYPERLINK("x")')
    sign_in(client, Role.VENDOR, order.hub)
    text = client.get("/ops/money/", {"file": "owing"}).text
    assert order.number in text and ",=HYPER" not in text and "'=HYPERLINK" in text


def test_admin_front_page_shows_the_money(order, admin_client):
    html = admin_client.get("/admin/").text
    assert "Still to collect" in html and "৳1,100" in html


def test_vendor_sees_what_it_has_been_paid_and_nobody_elses(order, client):
    other = HubFactory(city=order.hub.city)
    VendorPayment.objects.create(hub=order.hub, amount=777, method="bkash", note="November")
    VendorPayment.objects.create(hub=other, amount=888, method="cash")
    sign_in(client, Role.VENDOR, order.hub)
    html = client.get("/ops/money/").text
    assert "Paid to you" in html and "৳777" in html and "November" in html
    for query in ({}, {"vendor": other.pk}):
        assert "888" not in client.get("/ops/money/", query).text
    assert client.get(reverse("admin:payments_vendorpayment_add")).status_code == 403


def test_head_office_records_a_payment_to_a_vendor(order, admin_client, admin_user):
    admin_client.post(
        reverse("admin:payments_vendorpayment_add"),
        {"hub": order.hub_id, "amount": "500", "date": "2026-12-01", "method": "cash"},
    )
    assert VendorPayment.objects.get().recorded_by == admin_user
    assert AuditLog.objects.filter(action="vendor_payment.recorded").exists()
