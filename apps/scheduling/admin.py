from django.contrib import admin

from .models import DeliverySlot, SlotDay


@admin.register(DeliverySlot)
class DeliverySlotAdmin(admin.ModelAdmin):
    list_display = ("__str__", "capacity", "is_active")


@admin.register(SlotDay)
class SlotDayAdmin(admin.ModelAdmin):
    list_display = ("date", "hub", "slot", "capacity")
    list_filter = ("hub",)
    date_hierarchy = "date"
