from django.contrib import admin, messages
from django.shortcuts import redirect
from django.utils.html import format_html, format_html_join
from django.utils.safestring import mark_safe

from .models import Coupon, Order, OrderItem, Reminder, Review
from .selectors import orders_for
from .services import allowed_statuses, change_status


class ReadOnly:
    def has_add_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class ItemInline(ReadOnly, admin.TabularInline):
    model = OrderItem
    fields = readonly_fields = (
        "name",
        "design_photo",
        "design_name",
        "customisations",
        "sent_photo",
        "message",
        "quantity",
        "unit_price",
    )

    @admin.display(description="design", empty_value="No design")
    def design_photo(self, item):
        if not item.design_image:
            return None
        return format_html(
            '<a href="{0}" target="_blank" rel="noopener">'
            '<img src="{0}" alt="Open the photo" style="height:120px;border-radius:8px"></a>',
            item.design_image.url,
        )

    @admin.display(description="customer's photo", empty_value="None")
    def sent_photo(self, item):
        if not item.photo:
            return None
        return format_html(
            '<a href="{0}" target="_blank" rel="noopener">'
            '<img src="{0}" alt="Open the photo" style="height:120px;border-radius:8px"></a>',
            item.photo.url,
        )

    @admin.display(empty_value="None")
    def customisations(self, item):
        rows = ((option["name"], option["value"]) for option in item.options)
        return format_html_join(mark_safe("<br>"), "{}: {}", rows) or None


@admin.register(Order)
class OrderAdmin(ReadOnly, admin.ModelAdmin):
    list_display = ("number", "status", "date", "start", "name", "phone", "place", "hub", "total")
    list_filter = ("status", ("hub", admin.RelatedOnlyFieldListFilter), "date")
    search_fields = ("name", "phone")
    inlines = [ItemInline]
    actions = ["confirm", "cancel"]
    exclude = ("id", "token", "checkout_key", "slot_day")
    readonly_fields = [
        f.name
        for f in Order._meta.fields
        if f.name not in ("id", "token", "checkout_key", "slot_day")
    ]

    def get_queryset(self, request):
        return orders_for(request.user).order_by(*self.get_ordering(request) or ["-pk"])

    def change_view(self, request, object_id, form_url="", extra_context=None):
        order = self.get_object(request, object_id)
        allowed = order and self.has_change_permission(request, order)
        labels = {
            Order.Status.CONFIRMED: "Confirm order",
            Order.Status.CANCELLED: "Cancel order",
        }
        statuses = [
            {"value": status.value, "label": label}
            for status, label in labels.items()
            if allowed and status in allowed_statuses(order)
        ]
        extra = {**(extra_context or {}), "next_statuses": statuses}
        return super().change_view(request, object_id, form_url, extra)

    def save_model(self, request, obj, form, change):
        """Nothing on the page can be edited. The buttons move the order on."""

    def log_change(self, request, obj, message):
        """Status changes are in the audit log already."""

    def response_change(self, request, obj):
        for status in Order.Status:
            if f"_status_{status.value}" in request.POST:
                self._change(request, [obj], status)
        return redirect(request.path)

    def _change(self, request, orders, status):
        for order in orders:
            try:
                change_status(order, status, actor=request.user, request=request)
            except ValueError as error:
                self.message_user(request, f"{order}: {error}", messages.ERROR)
            else:
                self.message_user(request, f"{order}: {status.label}")

    @admin.action(description="Confirm selected orders", permissions=["change"])
    def confirm(self, request, queryset):
        self._change(request, queryset, Order.Status.CONFIRMED)

    @admin.action(description="Cancel selected orders", permissions=["change"])
    def cancel(self, request, queryset):
        self._change(request, queryset, Order.Status.CANCELLED)


@admin.register(Coupon)
class CouponAdmin(admin.ModelAdmin):
    list_display = ("code", "percent", "amount", "ends_on", "max_uses", "uses", "is_active")

    @admin.display(description="used")
    def uses(self, coupon):
        return coupon.orders.exclude(status=Order.Status.CANCELLED).count()


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("created_at", "order", "rating", "text", "is_published")
    list_editable = ("is_published",)
    list_filter = ("is_published", "rating")
    readonly_fields = ("order", "rating", "text")

    def has_add_permission(self, request):
        return False


@admin.register(Reminder)
class ReminderAdmin(ReadOnly, admin.ModelAdmin):
    list_display = ("order", "date", "send_on", "sent_at")

    def has_change_permission(self, request, obj=None):
        return False
