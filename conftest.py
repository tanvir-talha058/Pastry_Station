import pytest
from django.core.cache import cache


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()


@pytest.fixture
def admin_user(db, django_user_model):
    return django_user_model.objects.create_superuser("01700000000", "Admin", "pw-for-test")
