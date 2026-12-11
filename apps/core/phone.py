import re

from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

_BANGLA_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_ALLOWED = re.compile(r"\+?[0-9\s().-]+")
_BD_MOBILE = re.compile(r"(\+?88)?(01[3-9][0-9]{8})")


def normalize_bd_phone(raw: str) -> str:
    """Return a Bangladeshi mobile number as +8801XXXXXXXXX, or raise ValidationError."""
    text = (raw or "").strip().translate(_BANGLA_DIGITS)
    if _ALLOWED.fullmatch(text):
        match = _BD_MOBILE.fullmatch(re.sub(r"[\s().-]", "", text))
        if match:
            return "+88" + match.group(2)
    raise ValidationError(_("Enter a valid Bangladeshi mobile number."), code="invalid_phone")
