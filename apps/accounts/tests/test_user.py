import pytest
from django.contrib.auth import authenticate
from django.db import IntegrityError

from apps.accounts.models import User

pytestmark = pytest.mark.django_db


def test_create_user_normalizes_phone():
    user = User.objects.create_user("01712-345678", name="A")
    user.refresh_from_db()
    assert user.phone == "+8801712345678"


def test_duplicate_phone_in_other_format_rejected():
    User.objects.create_user("01712-345678")
    with pytest.raises(IntegrityError):
        User.objects.create_user("+880 1712345678")


def test_customer_has_unusable_password_by_default():
    user = User.objects.create_user("01712345678")
    assert not user.has_usable_password()
    assert not user.is_staff


def test_create_superuser_sets_flags():
    user = User.objects.create_superuser("01712345678", "Admin", "pw-for-test")
    assert user.is_staff and user.is_superuser
    assert user.check_password("pw-for-test")


def test_password_login_accepts_local_phone_format():
    User.objects.create_superuser("01712345678", "Admin", "pw-for-test")
    assert authenticate(username="01712-345678", password="pw-for-test") is not None


def test_login_with_malformed_phone_fails_cleanly():
    assert authenticate(username="nonsense", password="x") is None


def test_full_clean_normalizes_phone():
    user = User(phone="01712-345678", name="A", password="!")
    user.full_clean()
    assert user.phone == "+8801712345678"
