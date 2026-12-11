import pytest
from django.conf import settings as django_settings
from django.core.cache import cache
from django.utils import translation
from django_otp import DEVICE_ID_SESSION_KEY
from django_otp.plugins.otp_totp.models import TOTPDevice


@pytest.fixture(autouse=True)
def _reset_global_state(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"
    # Requests leave their language active on the thread.
    cache.clear()
    translation.activate(django_settings.LANGUAGE_CODE)


@pytest.fixture
def admin_user(db, django_user_model):
    return django_user_model.objects.create_superuser("01700000000", "Admin", "pw-for-test")


@pytest.fixture
def admin_client(client, admin_user):
    """A client signed in to the admin with both password and authenticator."""
    device = TOTPDevice.objects.create(user=admin_user, name="test", confirmed=True)
    client.force_login(admin_user)
    session = client.session
    session[DEVICE_ID_SESSION_KEY] = device.persistent_id
    session.save()
    return client
