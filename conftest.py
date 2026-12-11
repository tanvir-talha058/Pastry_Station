import pytest
from django.conf import settings
from django.core.cache import cache
from django.utils import translation


@pytest.fixture(autouse=True)
def _reset_global_state():
    # Requests leave their language active on the thread.
    cache.clear()
    translation.activate(settings.LANGUAGE_CODE)


@pytest.fixture
def admin_user(db, django_user_model):
    return django_user_model.objects.create_superuser("01700000000", "Admin", "pw-for-test")
