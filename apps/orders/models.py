"""Domain models for the orders app.

- :class:`Order`: top-level order with status lifecycle and a snapshot of
  the shipping address + contact phone captured at checkout time.
- :class:`OrderItem`: line item that snapshots the product name and
  price so the order history stays stable even if the product is later
  deleted or re-priced.

State machine::

    NEW ──(/pay/)──> PAID ──(admin)──> COMPLETED
      │                │
      └──(/cancel/)──┴──> CANCELLED
"""

from __future__ import annotations

from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from core.models import BaseModel


class OrderStatus(models.TextChoices):
    NEW = "NEW", "New"
    PAID = "PAID", "Paid"
    COMPLETED = "COMPLETED", "Completed"
    CANCELLED = "CANCELLED", "Cancelled"


class Order(BaseModel):
    """Customer order.

    Address fields are stored as flat strings (snapshot) rather than as a
    foreign key to a profile address so the historical order record is
    never retroactively changed by edits to the customer's address book.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="orders",
    )
    status = models.CharField(
        max_length=16,
        choices=OrderStatus.choices,
        default=OrderStatus.NEW,
    )
    total_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        validators=(MinValueValidator(Decimal("0.00")),),
    )

    # Shipping address snapshot
    shipping_country = models.CharField(max_length=64)
    shipping_city = models.CharField(max_length=128)
    shipping_street = models.CharField(max_length=255)
    shipping_postal_code = models.CharField(max_length=32)
    contact_phone = models.CharField(max_length=32)

    class Meta:
        verbose_name = "Order"
        verbose_name_plural = "Orders"
        ordering = ("-created_at",)
        indexes = [
            models.Index(fields=("user", "-created_at")),
            models.Index(fields=("status",)),
        ]

    def __str__(self) -> str:  # pragma: no cover - trivial
        return f"Order {self.pk} ({self.status})"


class OrderItem(BaseModel):
    """Line item inside an :class:`Order`.

    ``product_name`` and ``price`` are captured at creation time so the
    order remains a faithful record of what was bought at what price,
    even if the product is later deleted (``on_delete=PROTECT`` also
    helps prevent accidental loss of history).
    """

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(
        "catalog.Product",
        on_delete=models.PROTECT,
        related_name="order_items",
    )

    # Snapshots
    product_name = models.CharField(max_length=255)
    price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=(MinValueValidator(Decimal("0.00")),),
    )
    quantity = models.PositiveIntegerField(validators=(MinValueValidator(1),))

    class Meta:
        verbose_name = "Order item"
        verbose_name_plural = "Order items"
        ordering = ("created_at",)

    def __str__(self) -> str:  # pragma: no cover - trivial
        return f"{self.product_name} x {self.quantity}"

    @property
    def subtotal(self) -> Decimal:
        return self.price * self.quantity
