"""Models for the cart app.

- :class:`Cart`: one-per-user container created lazily on first access.
- :class:`CartItem`: line item referring to a :class:`Product`.

Stock availability is *not* reserved at cart time — it is checked on
``add_item``/``update_quantity`` and re-validated (with row locks) at
order creation time by :mod:`apps.orders.services`.
"""

from __future__ import annotations

from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from core.models import BaseModel


class Cart(BaseModel):
    """A user's shopping cart.

    There is at most one cart per user, enforced by ``OneToOneField``.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="cart",
    )

    class Meta:
        verbose_name = "Cart"
        verbose_name_plural = "Carts"
        ordering = ("-created_at",)

    def __str__(self) -> str:  # pragma: no cover - trivial
        return f"Cart of {self.user_id}"

    @property
    def total(self) -> Decimal:
        """Sum of ``quantity * price`` across all items."""
        total = Decimal("0")
        for item in self.items.all():
            total += item.subtotal
        return total

    @property
    def total_items(self) -> int:
        """Total number of units across all line items."""
        return sum(item.quantity for item in self.items.all())


class CartItem(BaseModel):
    """A single line item in a :class:`Cart`."""

    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(
        "catalog.Product",
        on_delete=models.PROTECT,
        related_name="cart_items",
    )
    quantity = models.PositiveIntegerField(validators=(MinValueValidator(1),))

    class Meta:
        verbose_name = "Cart item"
        verbose_name_plural = "Cart items"
        ordering = ("created_at",)
        constraints = [
            models.UniqueConstraint(
                fields=("cart", "product"),
                name="cart_item_unique_cart_product",
            ),
        ]

    def __str__(self) -> str:  # pragma: no cover - trivial
        return f"{self.product_id} x {self.quantity}"

    @property
    def subtotal(self) -> Decimal:
        """``quantity * product.price`` using the *current* product price."""
        return self.product.price * self.quantity
