import pytest

from apps.core.models import SiteSetting
from apps.core.settings_service import get_setting

pytestmark = pytest.mark.django_db


def test_get_setting_returns_value_and_default():
    SiteSetting.objects.create(key="slot_hold_minutes", value=15)
    assert get_setting("slot_hold_minutes") == 15
    assert get_setting("missing") is None
    assert get_setting("missing", 7) == 7


def test_falsy_value_is_not_replaced_by_default():
    SiteSetting.objects.create(key="cod_enabled", value=False)
    assert get_setting("cod_enabled", True) is False


def test_get_setting_reflects_update():
    setting = SiteSetting.objects.create(key="lead", value=24)
    assert get_setting("lead") == 24
    setting.value = 48
    setting.save()
    assert get_setting("lead") == 48


def test_get_setting_reflects_creation_after_a_miss():
    assert get_setting("lead", 1) == 1
    SiteSetting.objects.create(key="lead", value=24)
    assert get_setting("lead", 1) == 24


def test_get_setting_reflects_bulk_delete():
    SiteSetting.objects.create(key="lead", value=24)
    get_setting("lead")
    SiteSetting.objects.all().delete()
    assert get_setting("lead", "gone") == "gone"


def test_value_is_cached(django_assert_num_queries):
    SiteSetting.objects.create(key="lead", value=24)
    get_setting("lead")
    with django_assert_num_queries(0):
        get_setting("lead")
