"""Django admin for the catalog app."""

from __future__ import annotations

from django.contrib import admin

from apps.catalog.models import Category, Product, ProductImage


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 0
    fields = ("image", "order")
    ordering = ("order",)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "price", "stock", "is_active", "created_at")
    list_filter = ("is_active", "category", "created_at")
    search_fields = ("name", "slug", "description")
    prepopulated_fields = {"slug": ("name",)}
    readonly_fields = ("id", "created_at", "updated_at")
    raw_id_fields = ("category",)
    list_select_related = ("category",)
    list_per_page = 50
    date_hierarchy = "created_at"
    inlines = (ProductImageInline,)
    fieldsets = (
        (None, {"fields": ("category", "name", "slug", "description")}),
        ("Commercial", {"fields": ("price", "stock", "is_active")}),
        ("Specs", {"fields": ("attributes",)}),
        ("Media", {"fields": ("main_image",)}),
        ("Metadata", {"fields": ("id", "created_at", "updated_at")}),
    )


@admin.register(ProductImage)
class ProductImageAdmin(admin.ModelAdmin):
    list_display = ("product", "order", "created_at")
    search_fields = ("product__name",)
    raw_id_fields = ("product",)
    readonly_fields = ("id", "created_at", "updated_at")
