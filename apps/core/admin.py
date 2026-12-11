from django.contrib import admin, messages
from modeltranslation.admin import TranslationAdmin

from .models import AuditLog, City, Hub, Page, PickupPoint, SiteSetting, Zone
from .routing import vendor_for


@admin.register(City)
class CityAdmin(TranslationAdmin):
    list_display = ("name", "division", "is_active")
    list_filter = ("is_active", "division")
    search_fields = ("name",)


@admin.register(Hub)
class HubAdmin(TranslationAdmin):
    list_display = ("name", "city", "phone", "latitude", "longitude", "is_active")
    list_filter = ("city", "is_active")

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        others = Hub.objects.filter(city=obj.city, is_active=True)
        if others.count() > 1 and any(not hub.has_coordinates for hub in others):
            self.message_user(
                request,
                f"{obj.city} has more than one vendor. Give each a latitude and longitude, "
                "or orders cannot go to the nearest one.",
                messages.WARNING,
            )


@admin.register(Page)
class PageAdmin(TranslationAdmin):
    list_display = ("title", "slug", "position", "is_active")


@admin.register(Zone)
class ZoneAdmin(TranslationAdmin):
    list_display = ("name", "city", "vendor", "delivery_fee", "is_active")
    list_filter = ("city", "is_active")

    @admin.display(description="orders go to", empty_value="No vendor: not offered to customers")
    def vendor(self, zone):
        return vendor_for(zone)


@admin.register(PickupPoint)
class PickupPointAdmin(TranslationAdmin):
    list_display = ("name", "city", "hub", "is_active")
    list_filter = ("city", "is_active")


@admin.register(SiteSetting)
class SiteSettingAdmin(admin.ModelAdmin):
    list_display = ("key", "value", "description")
    search_fields = ("key", "description")


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "actor_label", "action", "target_type", "target_id")
    list_filter = ("action",)
    search_fields = ("actor_label", "target_id", "reason")
    date_hierarchy = "created_at"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
