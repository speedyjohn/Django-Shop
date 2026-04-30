"""DTO serializers for the cart app."""

from __future__ import annotations

from rest_framework import serializers

from apps.cart.models import Cart, CartItem


# --------------------------------------------------------------------------- #
# Inline product summary (kept small — full details live at /products/{slug}/)
# --------------------------------------------------------------------------- #
class _CartProductSerializer(serializers.Serializer[dict]):
    id = serializers.UUIDField(read_only=True)
    name = serializers.CharField(read_only=True)
    slug = serializers.SlugField(read_only=True)
    price = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    stock = serializers.IntegerField(read_only=True)
    main_image = serializers.ImageField(read_only=True)
    is_active = serializers.BooleanField(read_only=True)


# --------------------------------------------------------------------------- #
# Output
# --------------------------------------------------------------------------- #
class CartItemOutputSerializer(serializers.ModelSerializer[CartItem]):
    product = _CartProductSerializer(read_only=True)
    subtotal = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)

    class Meta:
        model = CartItem
        fields = ("id", "product", "quantity", "subtotal", "created_at", "updated_at")
        read_only_fields = fields


class CartOutputSerializer(serializers.ModelSerializer[Cart]):
    items = CartItemOutputSerializer(many=True, read_only=True)
    total = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    total_items = serializers.IntegerField(read_only=True)

    class Meta:
        model = Cart
        fields = ("id", "items", "total", "total_items", "created_at", "updated_at")
        read_only_fields = fields


# --------------------------------------------------------------------------- #
# Input
# --------------------------------------------------------------------------- #
class CartAddItemInputSerializer(serializers.Serializer[dict]):
    product_id = serializers.UUIDField()
    quantity = serializers.IntegerField(min_value=1)


class CartUpdateItemInputSerializer(serializers.Serializer[dict]):
    quantity = serializers.IntegerField(min_value=1)
