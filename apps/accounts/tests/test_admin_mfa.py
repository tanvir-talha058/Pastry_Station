from io import StringIO

import pytest
from django.core.management import CommandError, call_command
from django_otp.oath import TOTP
from django_otp.plugins.otp_totp.models import TOTPDevice

from apps.accounts.models import User

pytestmark = pytest.mark.django_db
PASSWORD = "pw-for-test"


@pytest.fixture
def staff():
    return User.objects.create_superuser("01712345678", "Admin", PASSWORD)


def current_token(device):
    totp = TOTP(device.bin_key, device.step, device.t0, device.digits, device.drift)
    return f"{totp.token():06d}"


def login(client, user, **extra):
    return client.post(
        "/admin/login/?next=/admin/",
        {"username": user.phone, "password": PASSWORD, "next": "/admin/", **extra},
    )


def test_admin_requires_verified_otp(client, staff):
    client.force_login(staff)
    r = client.get("/admin/")
    assert r.status_code == 302
    assert r.url.startswith("/admin/login/")


def test_password_without_token_is_refused(client, staff):
    TOTPDevice.objects.create(user=staff, name="phone", confirmed=True)
    assert login(client, staff).status_code == 200
    assert client.get("/admin/").status_code == 302


def test_wrong_token_is_refused(client, staff):
    device = TOTPDevice.objects.create(user=staff, name="phone", confirmed=True)
    login(client, staff, otp_device=device.persistent_id, otp_token="000000")
    assert client.get("/admin/").status_code == 302


def test_admin_access_with_verified_otp(client, staff):
    device = TOTPDevice.objects.create(user=staff, name="phone", confirmed=True)
    login(client, staff, otp_device=device.persistent_id, otp_token=current_token(device))
    assert client.get("/admin/").status_code == 200


def test_enrol_totp_lets_first_admin_in(client, staff):
    out = StringIO()
    call_command("enrol_totp", "01712-345678", stdout=out)
    assert "otpauth://totp/" in out.getvalue()
    device = TOTPDevice.objects.get(user=staff)
    login(client, staff, otp_device=device.persistent_id, otp_token=current_token(device))
    assert client.get("/admin/").status_code == 200


def test_enrol_totp_refuses_second_device(staff):
    call_command("enrol_totp", staff.phone, stdout=StringIO())
    with pytest.raises(CommandError, match="already"):
        call_command("enrol_totp", staff.phone, stdout=StringIO())


def test_enrol_totp_refuses_customers_and_unknown_numbers():
    User.objects.create_user("01812345678")
    for phone in ("01812345678", "01912345678", "nonsense"):
        with pytest.raises(CommandError, match="staff"):
            call_command("enrol_totp", phone, stdout=StringIO())
