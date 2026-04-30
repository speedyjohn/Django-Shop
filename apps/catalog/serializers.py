"""DTO serializers for the catalog app.

These serializers only describe HTTP request/response shapes. They never
call ``.save()`` or otherwise talk to the ORM — use services for that.
"""

from __future__ import annotations

from decimal import Decimal

from rest_framework import serializers

from apps.catalog.models import Category, Product, ProductImage


# --------------------------------------------------------------------------- #
# Output (response) serializers
# --------------------------------------------------------------------------- #
class CategoryOutputSerializer(serializers.ModelSerializer[Category]):
    class Meta:
        model = Category
        fields = ("id", "name", "slug", "description", "is_active", "created_at", "updated_at")
        read_only_fields = fields


class ProductImageOutputSerializer(serializers.ModelSerializer[ProductImage]):
    class Meta:
        model = ProductImage
        fields = ("id", "image", "order", "created_at")
        read_only_fields = fields


class ProductListOutputSerializer(serializers.ModelSerializer[Product]):
    """Compact representation used in list views."""

    category = CategoryOutputSerializer(read_only=True)

    class Meta:
        model = Product
        fields = (
            "id",
            "name",
            "slug",
            "category",
            "price",
            "stock",
            "is_in_stock",
            "main_image",
            "is_active",
            "created_at",
        )
        read_only_fields = fields


class ProductDetailOutputSerializer(serializers.ModelSerializer[Product]):
    """Full product representation for the detail endpoint."""

    category = CategoryOutputSerializer(read_only=True)
    images = ProductImageOutputSerializer(many=True, read_only=True)

    class Meta:
        model = Product
        fields = (
            "id",
            "name",
            "slug",
            "category",
            "description",
            "price",
            "stock",
            "is_in_stock",
            "attributes",
            "main_image",
            "images",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


# --------------------------------------------------------------------------- #
# Input (request) serializers — admin
# --------------------------------------------------------------------------- #
class CategoryCreateInputSerializer(serializers.Serializer[dict]):
    name = serializers.CharField(max_length=150)
    slug = serializers.SlugField(max_length=160, required=False)
    description = serializers.CharField(required=False, allow_blank=True)
    is_active = serializers.BooleanField(required=False, default=True)


class CategoryUpdateInputSerializer(serializers.Serializer[dict]):
    name = serializers.CharField(max_length=150, required=False)
    slug = serializers.SlugField(max_length=160, required=False)
    description = serializers.CharField(required=False, allow_blank=True)
    is_active = serializers.BooleanField(required=False)


class ProductCreateInputSerializer(serializers.Serializer[dict]):
    category_id = serializers.UUIDField()
    name = serializers.CharField(max_length=255)
    slug = serializers.SlugField(max_length=280, required=False)
    description = serializers.CharField(required=False, allow_blank=True)
    price = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0"))
    stock = serializers.IntegerField(min_value=0, default=0)
    attributes = serializers.JSONField(required=False)
    main_image = serializers.ImageField(required=False, allow_null=True)
    is_active = serializers.BooleanField(required=False, default=True)


class ProductUpdateInputSerializer(serializers.Serializer[dict]):
    category_id = serializers.UUIDField(required=False)
    name = serializers.CharField(max_length=255, required=False)
    slug = serializers.SlugField(max_length=280, required=False)
    description = serializers.CharField(required=False, allow_blank=True)
    price = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal("0"), required=False
    )
    stock = serializers.IntegerField(min_value=0, required=False)
    attributes = serializers.JSONField(required=False)
    main_image = serializers.ImageField(required=False, allow_null=True)
    is_active = serializers.BooleanField(required=False)


class ProductImportInputSerializer(serializers.Serializer[dict]):
    """``POST /admin/products/import/``.

    Accepts multipart/form-data with a single ``file`` field plus
    optional flags.
    """

    file = serializers.FileField()
    strict = serializers.BooleanField(required=False, default=False)
    async_import = serializers.BooleanField(required=False, default=False)


class ProductImportResultSerializer(serializers.Serializer[dict]):
    """Synchronous-import response."""

    created = serializers.IntegerField()
    errors = serializers.ListField(child=serializers.DictField())


class ProductImportAsyncResultSerializer(serializers.Serializer[dict]):
    """Async-import response (returns a task id to poll)."""

    task_id = serializers.CharField()
    status = serializers.CharField(default="queued")
