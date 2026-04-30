"""Django admin for the reviews app."""

from __future__ import annotations

from django.contrib import admin

from apps.reviews.models import Review


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("product", "user", "rating", "created_at")
    list_filter = ("rating", "created_at")
    search_fields = ("product__name", "user__email", "text")
    raw_id_fields = ("product", "user")
    readonly_fields = ("id", "created_at", "updated_at")
    list_per_page = 50
    date_hierarchy = "created_at"
    list_select_related = ("product", "user")
