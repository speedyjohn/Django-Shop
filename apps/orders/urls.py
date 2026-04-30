"""URL configuration for the orders app."""

from __future__ import annotations

from django.urls import path

from apps.orders.views import (
    AdminOrderDetailView,
    AdminOrderListView,
    OrderCancelView,
    OrderDetailView,
    OrderListCreateView,
    OrderPayView,
)

urlpatterns = [
    path("orders/", OrderListCreateView.as_view(), name="order-list-create"),
    path("orders/<uuid:pk>/", OrderDetailView.as_view(), name="order-detail"),
    path("orders/<uuid:pk>/pay/", OrderPayView.as_view(), name="order-pay"),
    path("orders/<uuid:pk>/cancel/", OrderCancelView.as_view(), name="order-cancel"),
    # Admin
    path("admin/orders/", AdminOrderListView.as_view(), name="admin-order-list"),
    path(
        "admin/orders/<uuid:pk>/",
        AdminOrderDetailView.as_view(),
        name="admin-order-detail",
    ),
]
