"""Proving that a customer holds the phone number they typed."""

import secrets

from django.core.cache import cache
from django.utils.crypto import constant_time_compare, salted_hmac
from django.utils.translation import gettext as _

from apps.core.limits import allow
from apps.core.settings_service import get_setting

from .services import send_sms, sms_on


def phone_check_on() -> bool:
    return sms_on() and get_setting("phone_check_enabled", False)


def _hash(phone, code) -> str:
    return salted_hmac("phone-code", f"{phone}:{code}").hexdigest()


def send_code(phone, ip) -> bool:
    """False when this number or this visitor has asked too often."""
    per_number = get_setting("otp_requests_per_10min", 3)
    if not allow(f"code:{phone}", per_number, 600) or not allow(f"code-ip:{ip}", 30, 600):
        return False
    code = f"{secrets.randbelow(1_000_000):06d}"
    ttl = get_setting("otp_ttl_seconds", 300)
    cache.set(f"code:{phone}", _hash(phone, code), ttl)
    cache.set(f"code-tries:{phone}", 0, ttl)
    send_sms(phone, _("%(code)s is your Pastry Station code.") % {"code": code}, is_secret=True)
    return True


def check_code(phone, code) -> bool:
    wanted = cache.get(f"code:{phone}")
    if not wanted:
        return False
    try:
        tries = cache.incr(f"code-tries:{phone}")
    except ValueError:
        return False
    if tries > get_setting("otp_max_attempts", 5):
        return False
    if not constant_time_compare(wanted, _hash(phone, code.strip())):
        return False
    cache.delete(f"code:{phone}")
    return True
