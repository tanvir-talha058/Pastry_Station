from django.contrib import admin
from modeltranslation.admin import TranslationAdmin

from .models import AuditLog, City, Hub, PickupPoint, SiteSetting, Zone
from .routing import vendor_for


@admin.register(City)
class CityAdmin(TranslationAdmin):
    list_display = ("name", "division", "is_active")
    list_filter = ("is_active", "division")
    search_fields = ("name",)


@admin.register(Hub)
class HubAdmin(TranslationAdmin):
    list_display = ("name", "city", "latitude", "longitude", "is_active")
    list_filter = ("city", "is_active")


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
