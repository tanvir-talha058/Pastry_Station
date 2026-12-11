from django.contrib import admin
from modeltranslation.admin import TranslationAdmin

from .models import City, Hub, PickupPoint, SiteSetting, Zone


@admin.register(City)
class CityAdmin(TranslationAdmin):
    list_display = ("name", "slug", "is_active")
    list_filter = ("is_active",)


@admin.register(Hub)
class HubAdmin(TranslationAdmin):
    list_display = ("name", "city", "is_active")
    list_filter = ("city", "is_active")


@admin.register(Zone)
class ZoneAdmin(TranslationAdmin):
    list_display = ("name", "city", "hub", "delivery_fee", "is_active")
    list_filter = ("city", "is_active")


@admin.register(PickupPoint)
class PickupPointAdmin(TranslationAdmin):
    list_display = ("name", "city", "hub", "is_active")
    list_filter = ("city", "is_active")


@admin.register(SiteSetting)
class SiteSettingAdmin(admin.ModelAdmin):
    list_display = ("key", "value", "description")
    search_fields = ("key", "description")
