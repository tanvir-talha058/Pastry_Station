from django.utils.functional import SimpleLazyObject

from .models import Page
from .settings_service import get_setting


def shop(request):
    """How to reach the shop, and its pages, for the footer."""
    return {
        "contact": SimpleLazyObject(
            lambda: {
                key: get_setting(f"contact_{key}", "")
                for key in ("phone", "whatsapp", "address", "facebook")
            }
        ),
        "pages": SimpleLazyObject(lambda: list(Page.objects.filter(is_active=True))),
    }
