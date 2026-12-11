from django.contrib.contenttypes.models import ContentType

from .models import AuditLog


def log(
    action: str, *, actor=None, target=None, changes: dict | None = None, reason="", request=None
) -> AuditLog:
    """Record a sensitive action. Call inside the same transaction as the change itself."""
    return AuditLog.objects.create(
        actor=actor,
        actor_label=str(actor) if actor else "",
        action=action,
        target_type=ContentType.objects.get_for_model(target) if target else None,
        target_id=str(target.pk) if target else "",
        changes=changes or {},
        reason=reason,
        ip=request.META.get("REMOTE_ADDR") if request else None,
    )
