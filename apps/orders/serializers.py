"""DTO serializers for the orders app."""

from __future__ import annotations

from rest_framework import serializers

from apps.orders.models import Order, OrderItem, OrderStatus


# --------------------------------------------------------------------------- #
# Output
# --------------------------------------------------------------------------- #
class OrderItemOutputSerializer(serializers.ModelSerializer[OrderItem]):
    subtotal = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)

    class Meta:
        model = OrderItem
        fields = (
            "id",
            "product",  # just the UUID so the frontend can link to /products/{id} if needed
            "product_name",
            "price",
            "quantity",
            "subtotal",
            "created_at",
        )
        read_only_fields = fields


class OrderOutputSerializer(serializers.ModelSerializer[Order]):
    items = OrderItemOutputSerializer(many=True, read_only=True)

    class Meta:
        model = Order
        fields = (
            "id",
            "user",
            "status",
            "total_amount",
            "shipping_country",
            "shipping_city",
            "shipping_street",
            "shipping_postal_code",
            "contact_phone",
            "items",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


# --------------------------------------------------------------------------- #
# Input
# --------------------------------------------------------------------------- #
class OrderCreateInputSerializer(serializers.Serializer[dict]):
    shipping_country = serializers.CharField(max_length=64)
    shipping_city = serializers.CharField(max_length=128)
    shipping_street = serializers.CharField(max_length=255)
    shipping_postal_code = serializers.CharField(max_length=32)
    contact_phone = serializers.CharField(max_length=32)


class OrderAdminStatusUpdateInputSerializer(serializers.Serializer[dict]):
    status = serializers.ChoiceField(choices=OrderStatus.choices)
