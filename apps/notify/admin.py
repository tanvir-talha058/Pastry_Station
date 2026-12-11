from django.contrib import admin

from .models import Sms


@admin.register(Sms)
class SmsAdmin(admin.ModelAdmin):
    list_display = ("created_at", "phone", "status", "message", "error")
    list_filter = ("status",)
    search_fields = ("phone",)
    fields = readonly_fields = ("phone", "message", "status", "attempts", "error", "sent_at")

    @admin.display(description="message")
    def message(self, sms):
        return "(a private code)" if sms.is_secret else sms.text

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
