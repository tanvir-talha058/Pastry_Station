"""Text messages, payments, coupons, photos, reviews and finding an order."""

import json
from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.files.storage import default_storage
from django.test import RequestFactory
from django.urls import reverse
from django.utils import timezone

from apps.catalogue.models import Design, Product, Variant
from apps.core.middleware import real_ip
from apps.core.models import Hub, Page, SiteSetting
from apps.notify import codes, services
from apps.notify.models import Sms
from apps.orders import photos
from apps.orders.models import Coupon, Order, OrderItem, Reminder, Review
from apps.orders.services import (
    CouponRefused,
    Line,
    TooManyOrders,
    change_status,
    lead_time,
    send_reminders,
)
from apps.payments import sslcommerz
from apps.payments.models import Payment
from apps.payments.services import due_now

from .test_designs import picture
from .test_shop import add, details, order_now, shop, whole  # noqa: F401

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("shop")]


def setting(key, value):
    SiteSetting.objects.get(key=key).delete()
    SiteSetting.objects.create(key=key, value=value)


@pytest.fixture
def sms(settings):
    settings.SMS_BACKEND = "console"


@pytest.fixture
def online(settings):
    settings.SSLCOMMERZ_STORE_ID = settings.SSLCOMMERZ_PASSWORD = "x"


def finish(order):
    for status in ("confirmed", "baking", "ready", "on_the_way", "completed"):
        order = change_status(order, status)
    return order


# Text messages


def test_no_texts_while_sms_is_off():
    order_now()
    assert not Sms.objects.exists()


def test_customer_and_vendor_are_told(sms):
    Hub.objects.update(phone="01812345678")
    order = order_now()
    mine, vendor = Sms.objects.order_by("pk")
    assert mine.phone == "+8801712345678"
    assert f"https://shop.test{order.get_absolute_url()}" in mine.text
    assert vendor.phone == "+8801812345678" and order.number in vendor.text
    assert "Rahim" not in vendor.text
    change_status(order, "confirmed")
    assert "confirmed" in Sms.objects.first().text


def test_undoing_a_step_texts_nobody(sms):
    order = change_status(order_now(), "confirmed")
    order = change_status(order, "baking")
    before = Sms.objects.count()
    change_status(order, "confirmed")
    assert Sms.objects.count() == before


def test_text_in_the_customers_language(sms, client):
    add(client)
    client.post("/bn" + reverse("checkout"), details())
    assert "/bn/order/" in Sms.objects.get().text


def test_failed_text_is_tried_again_and_then_given_up(sms, monkeypatch):
    def broken(*args):
        raise services.SmsError("no")

    monkeypatch.setitem(services.BACKENDS, "console", broken)
    message = services.send_sms("+8801712345678", "hi")
    Sms.objects.update(created_at=timezone.now() - timedelta(minutes=2))
    for status in ("queued", "queued", "failed"):
        services.retry_unsent()
        message.refresh_from_db()
        assert message.status == status


def test_text_is_sent_once(sms, monkeypatch):
    sent = []
    monkeypatch.setitem(services.BACKENDS, "console", lambda *a: sent.append(a))
    message = services.send_sms("+8801712345678", "hi")
    services.deliver_now(message.pk)
    services.deliver_now(message.pk)
    assert len(sent) == 1


def test_queue_being_down_does_not_stop_an_order(
    sms, monkeypatch, django_capture_on_commit_callbacks
):
    from apps.notify import tasks

    def down(*args):
        raise ConnectionError

    monkeypatch.setattr(tasks.deliver, "delay", down)
    with django_capture_on_commit_callbacks(execute=True):
        order_now()
    assert Sms.objects.get().status == "queued"


# Checking the phone


@pytest.fixture
def code_check(sms, monkeypatch):
    setting("phone_check_enabled", True)
    monkeypatch.setattr(codes.secrets, "randbelow", lambda n: 123456)


def test_phone_must_be_proven(code_check, client):
    add(client)
    html = client.post(reverse("checkout"), details()).text
    assert "one-time-code" in html and not Order.objects.exists()
    html = client.post(reverse("checkout"), details(code="999999")).text
    assert "wrong or too old" in html and not Order.objects.exists()
    client.post(reverse("checkout"), details(code="123456"))
    assert Order.objects.count() == 1


def test_proving_one_phone_does_not_prove_another(code_check, client):
    add(client)
    client.post(reverse("checkout"), details())
    client.post(reverse("checkout"), details(phone="01912345678", code="123456"))
    assert not Order.objects.exists()


def test_code_guesses_run_out(code_check):
    codes.send_code("+8801712345678", "1.1.1.1")
    assert not any(codes.check_code("+8801712345678", "000000") for _ in range(5))
    assert not codes.check_code("+8801712345678", "123456")


def test_codes_are_limited_and_wiped(code_check):
    assert [codes.send_code("+8801712345678", "1.1.1.1") for _ in range(4)] == [True] * 3 + [False]
    message = Sms.objects.first()
    services.deliver_now(message.pk)
    message.refresh_from_db()
    assert message.status == "sent" and message.text == ""


def test_code_works_once(code_check):
    codes.send_code("+8801712345678", "1.1.1.1")
    assert codes.check_code("+8801712345678", "123456")
    assert not codes.check_code("+8801712345678", "123456")


# Limits


def test_one_phone_cannot_flood_the_shop(client):
    for _ in range(3):
        order_now()
    with pytest.raises(TooManyOrders):
        order_now()
    add(client)
    assert "waiting for us to confirm" in client.post(reverse("checkout"), details()).text
    change_status(Order.objects.first(), "confirmed")
    order_now()


def test_only_our_own_proxy_is_believed():
    request = RequestFactory().get("/", headers={"X-Forwarded-For": "6.6.6.6, 1.2.3.4"})
    real_ip(lambda r: None)(request)
    assert request.META["REMOTE_ADDR"] == "1.2.3.4"


# Finding an order


@pytest.mark.parametrize("typed", ["PS-%05d", "%d", " ps-%d "])
def test_find_an_order(client, typed):
    order = order_now()
    response = client.post(reverse("find"), {"phone": "01712345678", "number": typed % order.pk})
    assert response.url == order.get_absolute_url()


def test_find_needs_the_right_phone_and_is_limited(client):
    order = order_now()
    wrong = {"phone": "01912345678", "number": order.number}
    assert "No order has" in client.post(reverse("find"), wrong).text
    for _ in range(10):
        html = client.post(reverse("find"), wrong).text
    assert "Too many tries" in html
    assert client.post(reverse("find"), {"phone": "x", "number": "x"}).status_code == 200


# Coupons


def coupon(**values):
    return Coupon.objects.create(**{"code": "EID", "percent": 10, **values})


def test_coupon_lowers_the_total(client):
    coupon()
    add(client)
    client.post(reverse("coupon"), {"code": " eid "})
    assert "−৳100" in client.get(reverse("basket")).text
    client.post(reverse("checkout"), details(expected_total="1000.00"))
    order = Order.objects.get()
    assert (order.subtotal, order.discount, order.total) == (1000, 100, 1000)
    assert order.coupon_code == "EID"
    assert "−৳100" in client.get(order.get_absolute_url()).text


@pytest.mark.parametrize(
    "values",
    [
        {"is_active": False},
        {"min_subtotal": 2000},
        {"max_uses": 0},
        {"starts_on": "2099-01-01"},
        {"ends_on": "2020-01-01"},
    ],
)
def test_coupon_that_does_not_apply(client, values):
    coupon(**values)
    add(client)
    client.post(reverse("coupon"), {"code": "EID"})
    assert "−৳" not in client.get(reverse("basket")).text


def test_coupon_once_per_customer_and_max_uses():
    code = coupon(max_uses=2)
    order_now(coupon=code, expected_total=Decimal(1000))
    with pytest.raises(CouponRefused):
        order_now(coupon=code, expected_total=Decimal(1000))
    other = {"coupon": code, "expected_total": Decimal(1000)}
    order_now(phone="+8801912345678", **other)
    with pytest.raises(CouponRefused):
        order_now(phone="+8801812345678", **other)
    assert Order.objects.count() == 2


def test_refused_coupon_comes_off_at_checkout(client):
    code = coupon()
    order_now(coupon=code, expected_total=Decimal(1000))
    add(client)
    client.post(reverse("coupon"), {"code": "EID"})
    html = client.post(reverse("checkout"), details(expected_total="1000.00")).text
    assert "used that code already" in html
    assert 'value="1100.00"' in html


def test_coupon_never_makes_cakes_cost_less_than_nothing():
    assert coupon(percent=None, amount=5000).discount_on(Decimal(1000)) == 1000


# Photos


def send_photo(client, **change):
    return add(client, photo=picture(**change))


def test_customer_photo_is_priced_kept_and_shown(client, admin_client):
    send_photo(client)
    assert "1,500" in client.get(reverse("basket")).text
    client.post(reverse("checkout"), details(expected_total="1600.00"))
    item = OrderItem.objects.get()
    assert item.unit_price == 1500 and item.photo.name.startswith("customers/")
    assert "rose" not in item.photo.name
    order = item.order
    assert item.photo.url in client.get(order.get_absolute_url()).text
    assert item.photo.url in admin_client.get(reverse("ops:order", args=[order.pk])).text


def test_bad_photo_is_refused(client):
    from django.core.files.uploadedfile import SimpleUploadedFile

    response = add(client, photo=SimpleUploadedFile("a.png", b"<script>"))
    assert "undamaged" in client.get(response.url).text
    assert not client.session.get("basket")


def test_photo_is_ignored_when_not_offered(client):
    setting("photo_cake_enabled", False)
    send_photo(client)
    assert "photo" not in client.session["basket"][0]
    assert "own-photo" not in client.get(reverse("product", args=["vanilla"])).text


def test_unordered_photos_are_swept_up(client, monkeypatch):
    send_photo(client)
    name = client.session["basket"][0]["photo"]
    assert photos.sweep() == 0
    old = timezone.now() - timedelta(days=31)
    monkeypatch.setattr(type(default_storage), "get_modified_time", lambda *a: old, raising=False)
    OrderItem.objects.create(
        order=order_now(), name="x", look="pandan", is_slice=False, photo=name,
        unit_price=1, quantity=1,
    )  # fmt: skip
    assert photos.sweep() == 0
    OrderItem.objects.filter(photo=name).delete()
    assert photos.sweep() == 1


# What a design needs


def test_tall_design_needs_a_big_cake_and_more_time(client):
    design = Design.objects.create(
        name="Tall", image=picture(), min_pounds=2, extra_hours=24, decoration="tiered"
    )
    response = add(client, design=design.pk)
    assert "bigger cake" in client.get(response.url).text
    big = Variant.objects.get(product__slug="premium-coconut", pounds=2)
    add(client, variant=big.pk, design=design.pk)
    assert len(client.session["basket"]) == 1
    assert lead_time([Line("a", big, 1, "", design)]) == timedelta(hours=48)
    html = client.get(big.product.get_absolute_url(), {"design": design.pk}).text
    assert f'value="{big.pk}" data-price="2000.00" data-slice="" data-pounds="2.0"' in html
    assert "2 lb or more" in html


# Reviews, reminders, ordering again


def test_review_after_delivery_is_shown_once_approved(client):
    order = order_now()
    url = reverse("review", args=[order.token])
    assert client.post(url, {"rating": 5}).status_code == 404
    finish(order)
    assert "How was the cake?" in client.get(order.get_absolute_url()).text
    client.post(url, {"rating": 9, "text": "x"})
    assert not Review.objects.exists()
    client.post(url, {"rating": 5, "text": "Lovely <b>cake</b>"})
    client.post(url, {"rating": 1, "text": "again"})
    assert Review.objects.get().rating == 5
    assert "Lovely" not in client.get("/").text
    Review.objects.update(is_published=True)
    for page in ("/", whole().product.get_absolute_url()):
        assert "Lovely &lt;b&gt;" in client.get(page).text
    assert "Lovely" not in client.get(reverse("product", args=["vanilla"])).text


def test_reminder_goes_out_once(sms):
    order = order_now(remind=True)
    assert send_reminders() == 0
    Reminder.objects.update(send_on=timezone.localdate())
    assert (send_reminders(), send_reminders()) == (1, 0)
    assert order.get_absolute_url() in Sms.objects.first().text


def test_order_again(client):
    design = Design.objects.create(name="Rose", image=picture(), price=300)
    add(client, design=design.pk, message="Mitu")
    client.post(reverse("checkout"), details(expected_total="1400.00"))
    order = Order.objects.get()
    again = reverse("again", args=[order.token])
    client.post(again)
    row = client.session["basket"][0]
    assert (row["design"], row["message"]) == (design.pk, "Mitu")
    Design.objects.all().delete()
    response = client.post(again)
    assert "no longer available" in client.get(response.url).text


# Payment


def paid(payment, **change):
    return {
        "status": "VALID",
        "tran_id": str(payment.reference),
        "amount": f"{payment.amount:.2f}",
        "currency_type": "BDT",
        "risk_level": "0",
        **change,
    }


def start_paying(client, monkeypatch, order):
    page = "https://sandbox.sslcommerz.com/pay"
    monkeypatch.setattr(
        sslcommerz, "_ask", lambda *a: {"status": "SUCCESS", "GatewayPageURL": page}
    )
    assert client.post(reverse("pay", args=[order.token])).url == page
    return Payment.objects.latest("pk")


def test_no_pay_button_until_set_up(client):
    order = order_now()
    assert "Pay ৳" not in client.get(order.get_absolute_url()).text
    client.post(reverse("pay", args=[order.token]))
    assert not Payment.objects.exists()


def test_paying_the_advance(online, client, monkeypatch):
    order = order_now()
    assert "Pay ৳550" in client.get(order.get_absolute_url()).text
    payment = start_paying(client, monkeypatch, order)
    monkeypatch.setattr(sslcommerz, "_ask", lambda *a: paid(payment))
    said = {"tran_id": payment.reference, "val_id": "v"}
    assert client.post(reverse("pay-back"), said).url == order.get_absolute_url()
    assert client.post(reverse("pay-ipn"), said).status_code == 200
    assert (order.paid, order.to_pay, due_now(order)) == (550, 550, 0)
    assert "Pay ৳" not in client.get(order.get_absolute_url()).text


@pytest.mark.parametrize(
    "change",
    [
        {"status": "FAILED"},
        {"amount": "1.00"},
        {"currency_type": "USD"},
        {"tran_id": "other"},
        {"amount": "x"},
    ],
)
def test_payment_that_does_not_add_up(online, client, monkeypatch, change):
    order = order_now()
    payment = start_paying(client, monkeypatch, order)
    monkeypatch.setattr(sslcommerz, "_ask", lambda *a: paid(payment, **change))
    client.post(reverse("pay-back"), {"tran_id": payment.reference, "val_id": "v"})
    assert order.paid == 0


def test_risky_payment_waits_for_staff(online, client, monkeypatch):
    order = order_now()
    payment = start_paying(client, monkeypatch, order)
    monkeypatch.setattr(sslcommerz, "_ask", lambda *a: paid(payment, risk_level="1"))
    client.post(reverse("pay-ipn"), {"tran_id": payment.reference, "val_id": "v"})
    payment.refresh_from_db()
    assert payment.status == "review" and order.paid == 0


def test_payment_company_being_down(online, client, monkeypatch):
    order = order_now()
    payment = start_paying(client, monkeypatch, order)

    def down(*args):
        raise sslcommerz.GatewayError

    monkeypatch.setattr(sslcommerz, "_ask", down)
    said = {"tran_id": payment.reference, "val_id": "v"}
    assert client.post(reverse("pay-back"), said).url == order.get_absolute_url()
    assert client.post(reverse("pay-ipn"), said).status_code == 502
    response = client.post(reverse("pay", args=[order.token]), follow=True)
    assert "did not open" in response.text
    assert client.post(reverse("pay-back"), {"tran_id": "x"}).url == "/"


def test_customer_is_only_sent_to_sslcommerz(online, client, monkeypatch):
    order = order_now()
    bad = {"status": "SUCCESS", "GatewayPageURL": "https://sslcommerz.com.evil.test/"}
    monkeypatch.setattr(sslcommerz, "_ask", lambda *a: bad)
    assert client.post(reverse("pay", args=[order.token])).url == order.get_absolute_url()


def test_staff_record_a_payment(admin_client, client):
    order = order_now()
    url = reverse("ops:payment", args=[order.pk])
    html = admin_client.post(url, {"amount": "5000", "method": "cash"}).text
    assert "up to what is left" in html and order.paid == 0
    admin_client.post(url, {"amount": "100", "method": "online"})
    assert order.paid == 0
    admin_client.post(url, {"amount": "600", "method": "bkash"})
    assert (order.paid, order.to_pay) == (600, 500)
    client.logout()
    assert client.post(url, {"amount": "1", "method": "cash"}).status_code == 302
    assert order.paid == 600


# Pages and search engines


def test_pages_are_hidden_until_checked(client):
    url = reverse("page", args=["refunds"])
    assert client.get(url).status_code == 404
    assert url not in client.get("/").text
    Page.objects.update(is_active=True)
    assert client.get(url).status_code == 200
    assert url in client.get("/").text


def test_contact_is_shown_once_set(client):
    assert "tel:" not in client.get("/").text
    setting("contact_phone", "01712 345678")
    setting("contact_facebook", "javascript:alert(1)")
    html = client.get("/").text
    assert 'href="tel:01712345678"' in html and "javascript:" not in html


def test_search_engines_and_sharing(client):
    html = client.get(reverse("product", args=["vanilla"])).text
    assert 'hreflang="bn" href="http://testserver/bn/cakes/vanilla/"' in html
    assert "http://testserver/static/img/share/vanilla.jpg" in html
    data = html.split('<script type="application/ld+json">')[1].split("</script>")[0]
    assert json.loads(data)["offers"]["highPrice"] == "2400.00"
    xml = client.get("/sitemap.xml").text
    assert "/bn/cakes/vanilla/" in xml and "/ops/" not in xml
    assert "Disallow: /order/" in client.get("/robots.txt").text


def test_product_data_cannot_break_out_of_its_script(client):
    Product.objects.filter(slug="vanilla").update(description_en="</script><script>bad")
    html = client.get(reverse("product", args=["vanilla"])).text
    assert "</script><script>bad" not in html
