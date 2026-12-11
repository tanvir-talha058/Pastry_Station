from decimal import Decimal

import pytest
from django.contrib import admin
from django.urls import reverse

from apps.accounts.tests.factories import StaffFactory
from apps.core import audit
from apps.core.models import AuditLog
from apps.core.tests.factories import ZoneFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def entry():
    return audit.log("test.action")


def test_log_records_actor_target_and_changes(rf):
    user, zone = StaffFactory(), ZoneFactory()
    request = rf.get("/", REMOTE_ADDR="203.0.113.9")
    entry = audit.log(
        "zone.fee_changed",
        actor=user,
        target=zone,
        changes={"delivery_fee": [Decimal("100.00"), Decimal("120.00")]},
        reason="Fuel",
        request=request,
    )
    entry.refresh_from_db()
    assert entry.actor == user
    assert entry.target_type.model_class() is type(zone)
    assert entry.target_id == str(zone.pk)
    assert entry.changes == {"delivery_fee": ["100.00", "120.00"]}
    assert entry.reason == "Fuel"
    assert entry.ip == "203.0.113.9"


def test_log_needs_only_an_action(entry):
    entry.refresh_from_db()
    assert (entry.actor, entry.target_type, entry.target_id, entry.ip) == (None, None, "", None)
    assert entry.changes == {}


def test_updating_entry_raises(entry):
    entry.reason = "edited"
    with pytest.raises(PermissionError):
        entry.save()


def test_deleting_entry_raises(entry):
    with pytest.raises(PermissionError):
        entry.delete()
    assert AuditLog.objects.count() == 1


def test_queryset_update_and_delete_raise(entry):
    with pytest.raises(PermissionError):
        AuditLog.objects.update(reason="edited")
    with pytest.raises(PermissionError):
        AuditLog.objects.all().delete()


def test_entry_still_names_actor_after_user_is_deleted():
    user = StaffFactory()
    label = str(user)
    entry = audit.log("test.action", actor=user)
    user.delete()
    entry.refresh_from_db()
    assert entry.actor is None
    assert entry.actor_label == label


def test_admin_has_no_delete_permission(rf, admin_user, entry):
    request = rf.get("/")
    request.user = admin_user
    model_admin = admin.site._registry[AuditLog]
    assert not model_admin.has_add_permission(request)
    assert not model_admin.has_change_permission(request, entry)
    assert not model_admin.has_delete_permission(request, entry)


def test_admin_can_view_entries(admin_client, entry):
    assert admin_client.get(reverse("admin:core_auditlog_changelist")).status_code == 200
    url = reverse("admin:core_auditlog_change", args=[entry.pk])
    assert admin_client.get(url).status_code == 200
