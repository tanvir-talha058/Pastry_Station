import pytest
from django.core.exceptions import ValidationError

from apps.core.phone import normalize_bd_phone


@pytest.mark.parametrize(
    "raw",
    [
        "01712345678",
        "+8801712345678",
        "8801712345678",
        "+880 1712-345678",
        " 01712 345 678 ",
        "০১৭১২৩৪৫৬৭৮",
        "+৮৮০১৭১২৩৪৫৬৭৮",
    ],
)
def test_normalizes_variants(raw):
    assert normalize_bd_phone(raw) == "+8801712345678"


@pytest.mark.parametrize(
    "raw",
    [
        "0171234567",
        "01212345678",
        "021234567",
        "abc",
        "",
        "+1 2025550100",
        "+01712345678",
        "01712345678x9",
        "٠١٧١٢٣٤٥٦٧٨",
    ],
)
def test_rejects_invalid(raw):
    with pytest.raises(ValidationError):
        normalize_bd_phone(raw)
