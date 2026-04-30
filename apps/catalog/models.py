"""Domain models for the catalog app.

- :class:`Category`: top-level grouping for products.
- :class:`Product`: sellable item with price, stock, JSON attributes and image.
- :class:`ProductImage`: secondary images attached to a product (ordered gallery).

The GIN index on ``Product.attributes`` is defined in the initial migration
(not here) so it can be declared conditionally for PostgreSQL only —
SQLite used in fast unit tests would reject it.
"""

from __future__ import annotations

from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models

from core.models import BaseModel


class Category(BaseModel):
    """A category groups products in the storefront navigation."""

    name = models.CharField(max_length=150, unique=True)
    slug = models.SlugField(max_length=160, unique=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        verbose_name = "Category"
        verbose_name_plural = "Categories"
        ordering = ("name",)

    def __str__(self) -> str:  # pragma: no cover - trivial
        return self.name


class Product(BaseModel):
    """A sellable product."""

    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="products",
    )
    name = models.CharField(max_length=255)
    slug = models.SlugField(max_length=280, unique=True)
    description = models.TextField(blank=True)

    price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=(MinValueValidator(Decimal("0.00")),),
    )
    stock = models.PositiveIntegerField(default=0)

    # Flexible per-product specs: {"ram": "16GB", "cpu": "M3"}
    attributes = models.JSONField(default=dict, blank=True)

    main_image = models.ImageField(upload_to="products/main/", blank=True)

    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Product"
        verbose_name_plural = "Products"
        ordering = ("-created_at",)
        indexes = [
            models.Index(fields=("category", "is_active")),
            models.Index(fields=("price",)),
            models.Index(fields=("is_active", "-created_at")),
        ]

    def __str__(self) -> str:  # pragma: no cover - trivial
        return self.name

    @property
    def is_in_stock(self) -> bool:
        return self.stock > 0


class ProductImage(BaseModel):
    """Secondary image attached to a :class:`Product`."""

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="images",
    )
    image = models.ImageField(upload_to="products/gallery/")
    order = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = "Product image"
        verbose_name_plural = "Product images"
        ordering = ("order", "created_at")

    def __str__(self) -> str:  # pragma: no cover - trivial
        return f"Image #{self.order} for {self.product_id}"
