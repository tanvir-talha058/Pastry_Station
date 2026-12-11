from django.contrib import admin

from apps.core import audit

from .models import Payment, VendorPayment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("created_at", "order", "amount", "method", "status", "recorded_by")
    list_filter = ("status", "method")
    search_fields = ("order__phone", "order__name", "provider_reference")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(VendorPayment)
class VendorPaymentAdmin(admin.ModelAdmin):
    list_display = ("date", "hub", "amount", "method", "note", "recorded_by")
    list_filter = ("hub", "method")
    date_hierarchy = "date"

    def save_model(self, request, obj, form, change):
        if not change:
            obj.recorded_by = request.user
        super().save_model(request, obj, form, change)
        self._log(request, obj, "changed" if change else "recorded")

    def delete_model(self, request, obj):
        self._log(request, obj, "deleted")
        super().delete_model(request, obj)

    def delete_queryset(self, request, queryset):
        for payment in queryset:
            self.delete_model(request, payment)

    def _log(self, request, obj, what):
        audit.log(
            f"vendor_payment.{what}",
            actor=request.user,
            target=obj,
            changes={"vendor": str(obj.hub), "amount": str(obj.amount), "date": str(obj.date)},
            request=request,
        )
