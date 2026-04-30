"""Read queries for the catalog domain."""

from __future__ import annotations

import uuid
from typing import Any

from django.db.models import QuerySet

from apps.catalog.models import Category, Product


# --------------------------------------------------------------------------- #
# Categories
# --------------------------------------------------------------------------- #
def category_list_active() -> QuerySet[Category]:
    """All active categories, ordered by name."""
    return Category.objects.filter(is_active=True).order_by("name")


def category_list_all() -> QuerySet[Category]:
    """Admin view: all categories regardless of ``is_active``."""
    return Category.objects.all().order_by("name")


def category_get_by_slug(*, slug: str, only_active: bool = True) -> Category | None:
    """Fetch a category by slug."""
    qs = Category.objects.filter(slug=slug)
    if only_active:
        qs = qs.filter(is_active=True)
    return qs.first()


def category_get_by_id(*, category_id: uuid.UUID | str) -> Category | None:
    return Category.objects.filter(pk=category_id).first()


# --------------------------------------------------------------------------- #
# Products
# --------------------------------------------------------------------------- #
def product_list_public() -> QuerySet[Product]:
    """Products visible to anonymous customers.

    Filters out inactive products and products belonging to inactive
    categories. Prefetches category for list rendering.
    """
    return (
        Product.objects.select_related("category")
        .filter(is_active=True, category__is_active=True)
        .order_by("-created_at")
    )


def product_list_admin() -> QuerySet[Product]:
    """Admin view — returns everything, no visibility filters."""
    return Product.objects.select_related("category").order_by("-created_at")


def product_get_by_slug(*, slug: str, only_visible: bool = True) -> Product | None:
    qs = Product.objects.select_related("category").filter(slug=slug)
    if only_visible:
        qs = qs.filter(is_active=True, category__is_active=True)
    return qs.prefetch_related("images").first()


def product_get_by_id(
    *,
    product_id: uuid.UUID | str,
    only_visible: bool = False,
) -> Product | None:
    qs = Product.objects.select_related("category").filter(pk=product_id)
    if only_visible:
        qs = qs.filter(is_active=True, category__is_active=True)
    return qs.first()


def product_attributes_distinct(*, key: str) -> list[Any]:
    """Return the distinct values seen for ``attributes[key]``.

    Useful for building faceted filters on the frontend. PostgreSQL only —
    falls back to a Python-side unique for non-PG backends.
    """
    values: set[Any] = set()
    for attrs in Product.objects.filter(is_active=True).values_list("attributes", flat=True):
        if isinstance(attrs, dict) and key in attrs:
            values.add(attrs[key])
    return sorted(values, key=str)
