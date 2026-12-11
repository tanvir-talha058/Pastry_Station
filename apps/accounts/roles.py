from django.contrib.auth.models import Group
from django.db import models
from django.utils.translation import gettext_lazy as _


class Role(models.TextChoices):
    """Staff roles. Each is a Group whose name is the value."""

    SUPER_ADMIN = "super_admin", _("Super admin")
    MANAGER = "manager", _("Business manager")
    CUSTOMER_SERVICE = "customer_service", _("Customer service")
    PRODUCTION = "production", _("Production")
    DELIVERY_COORDINATOR = "delivery_coordinator", _("Delivery coordinator")
    RIDER = "rider", _("Rider")
    FINANCE = "finance", _("Finance")
    MARKETING = "marketing", _("Marketing")


def ensure_role_groups() -> None:
    for name in Role.values:
        Group.objects.get_or_create(name=name)


def user_has_role(user, role: Role) -> bool:
    return user.is_staff and user.is_active and user.groups.filter(name=role.value).exists()
