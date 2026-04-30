"""Django admin for the orders app."""

from __future__ import annotations

from django.contrib import admin, messages
from django.db.models import QuerySet
from django.http import HttpRequest

from apps.orders.models import Order, OrderItem, OrderStatus
from apps.orders.services import order_change_status_admin


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    raw_id_fields = ("product",)
    readonly_fields = (
        "id",
        "product",
        "product_name",
        "price",
        "quantity",
        "subtotal",
        "created_at",
        "updated_at",
    )
    can_delete = False

    def has_add_permission(self, request: HttpRequest, obj=None) -> bool:
        return False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "status", "total_amount", "created_at")
    list_filter = ("status", "created_at")
    search_fields = ("id", "user__email", "contact_phone", "shipping_city")
    raw_id_fields = ("user",)
    readonly_fields = (
        "id",
        "total_amount",
        "shipping_country",
        "shipping_city",
        "shipping_street",
        "shipping_postal_code",
        "contact_phone",
        "created_at",
        "updated_at",
    )
    inlines = (OrderItemInline,)
    actions = ("mark_as_paid", "mark_as_completed", "cancel_orders")
    list_per_page = 50
    date_hierarchy = "created_at"
    list_select_related = ("user",)

    @admin.action(description="Mark selected orders as PAID")
    def mark_as_paid(self, request: HttpRequest, queryset: QuerySet[Order]) -> None:
        self._bulk_transition(request, queryset, OrderStatus.PAID)

    @admin.action(description="Mark selected orders as COMPLETED")
    def mark_as_completed(self, request: HttpRequest, queryset: QuerySet[Order]) -> None:
        self._bulk_transition(request, queryset, OrderStatus.COMPLETED)

    @admin.action(description="Cancel selected orders (returns stock)")
    def cancel_orders(self, request: HttpRequest, queryset: QuerySet[Order]) -> None:
        self._bulk_transition(request, queryset, OrderStatus.CANCELLED)

    def _bulk_transition(
        self,
        request: HttpRequest,
        queryset: QuerySet[Order],
        target: OrderStatus,
    ) -> None:
        ok, failed = 0, 0
        for order in queryset:
            try:
                order_change_status_admin(order=order, new_status=target.value)
                ok += 1
            except Exception:
                failed += 1
        if ok:
            self.message_user(request, f"{ok} order(s) transitioned to {target}.")
        if failed:
            self.message_user(
                request,
                f"{failed} order(s) rejected (invalid transition).",
                level=messages.WARNING,
            )


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ("order", "product_name", "quantity", "price")
    search_fields = ("order__id", "product_name")
    raw_id_fields = ("order", "product")
    readonly_fields = ("id", "created_at", "updated_at")
