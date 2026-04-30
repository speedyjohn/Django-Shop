"""Business logic for the orders app.

Responsibilities:

- Convert a non-empty cart into an :class:`Order` atomically, while
  decrementing product stock under ``SELECT FOR UPDATE`` to prevent
  oversell under concurrent checkouts.
- Enforce the order state machine: NEW → PAID → COMPLETED with
  NEW/PAID → CANCELLED. Cancellation returns stock to products.
- Gate order creation on ``is_email_verified``.
"""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import F

from apps.cart.models import Cart
from apps.catalog.models import Product
from apps.orders.models import Order, OrderItem, OrderStatus
from core.exceptions import (
    ConflictError,
    InsufficientStockError,
    PermissionDeniedError,
    ValidationError,
)

User = get_user_model()


# --------------------------------------------------------------------------- #
# Creation
# --------------------------------------------------------------------------- #
SHIPPING_REQUIRED_FIELDS = (
    "shipping_country",
    "shipping_city",
    "shipping_street",
    "shipping_postal_code",
    "contact_phone",
)


def _validate_shipping(data: dict[str, Any]) -> None:
    missing = [f for f in SHIPPING_REQUIRED_FIELDS if not data.get(f)]
    if missing:
        raise ValidationError(
            "Shipping information is incomplete.",
            code="INVALID_SHIPPING",
            details={"missing_fields": missing},
        )


@transaction.atomic
def order_create_from_cart(
    *,
    user: User,  # type: ignore[valid-type]
    shipping: dict[str, Any],
) -> Order:
    """Create a new order from the user's cart.

    Validates the shipping address, fetches the cart, re-locks each
    product row with ``SELECT FOR UPDATE`` and re-checks stock, snapshots
    the product name and price, decrements stock, clears the cart.

    Args:
        user: The authenticated customer placing the order. Must have
            ``is_email_verified=True``.
        shipping: Dict with keys ``shipping_country``, ``shipping_city``,
            ``shipping_street``, ``shipping_postal_code``, ``contact_phone``.

    Returns:
        The freshly created order in status ``NEW``.

    Raises:
        PermissionDeniedError: Email is not verified.
        ValidationError: Shipping is incomplete or the cart is empty.
        InsufficientStockError: Any item has insufficient stock after locking.
    """
    if not getattr(user, "is_email_verified", False):
        raise PermissionDeniedError(
            "Email must be verified before placing an order.",
            code="EMAIL_NOT_VERIFIED",
        )

    _validate_shipping(shipping)

    cart = Cart.objects.filter(user=user).prefetch_related("items__product").first()
    if cart is None or not cart.items.exists():
        raise ValidationError(
            "Cart is empty.",
            code="EMPTY_CART",
        )

    # Pull every product id in the cart, lock them in a stable order
    # (by pk) to avoid deadlocks when two concurrent checkouts touch
    # overlapping products.
    product_ids = sorted(str(item.product_id) for item in cart.items.all())
    locked_products: dict[str, Product] = {
        str(p.pk): p for p in Product.objects.select_for_update().filter(pk__in=product_ids)
    }

    # Validate availability and active status under the lock.
    for item in cart.items.all():
        product = locked_products.get(str(item.product_id))
        if product is None or not product.is_active:
            raise ValidationError(
                f"Product '{item.product.name}' is no longer available.",
                code="PRODUCT_UNAVAILABLE",
                details={"product_id": str(item.product_id)},
            )
        if item.quantity > product.stock:
            raise InsufficientStockError(
                f"Not enough stock for '{product.name}'.",
                details={
                    "product_id": str(product.pk),
                    "requested": item.quantity,
                    "available": product.stock,
                },
            )

    # Create the order shell first so OrderItem rows can point at it.
    total = Decimal("0")
    for item in cart.items.all():
        total += locked_products[str(item.product_id)].price * item.quantity

    order = Order.objects.create(
        user=user,
        status=OrderStatus.NEW,
        total_amount=total,
        **{k: shipping[k] for k in SHIPPING_REQUIRED_FIELDS},
    )

    # Snapshot items + decrement stock.
    for item in cart.items.all():
        product = locked_products[str(item.product_id)]
        OrderItem.objects.create(
            order=order,
            product=product,
            product_name=product.name,
            price=product.price,
            quantity=item.quantity,
        )
        # F() for race-free decrement even inside the locked row.
        Product.objects.filter(pk=product.pk).update(stock=F("stock") - item.quantity)

    # Empty the cart
    cart.items.all().delete()
    cart.save(update_fields=("updated_at",))

    # Reload to get fresh totals + prefetched items for the response.
    return Order.objects.select_related("user").prefetch_related("items__product").get(pk=order.pk)


# --------------------------------------------------------------------------- #
# State transitions
# --------------------------------------------------------------------------- #
_ALLOWED_ADMIN_TRANSITIONS: dict[OrderStatus, set[OrderStatus]] = {
    OrderStatus.NEW: {OrderStatus.PAID, OrderStatus.CANCELLED},
    OrderStatus.PAID: {OrderStatus.COMPLETED, OrderStatus.CANCELLED},
    OrderStatus.COMPLETED: set(),
    OrderStatus.CANCELLED: set(),
}


@transaction.atomic
def order_pay(*, user: User, order_id: uuid.UUID | str) -> Order:  # type: ignore[valid-type]
    """Stub payment: NEW → PAID.

    Owner-only operation. In production this would be called by a
    webhook once the payment gateway reports success.
    """
    order = Order.objects.select_for_update().filter(pk=order_id, user=user).first()
    if order is None:
        from core.exceptions import NotFoundError

        raise NotFoundError(
            "Order not found.",
            code="ORDER_NOT_FOUND",
            details={"order_id": str(order_id)},
        )

    if order.status != OrderStatus.NEW:
        raise ConflictError(
            f"Cannot pay an order in status '{order.status}'.",
            code="INVALID_ORDER_STATUS",
            details={"status": order.status},
        )

    order.status = OrderStatus.PAID
    order.save(update_fields=("status", "updated_at"))
    return order


@transaction.atomic
def order_cancel(*, user: User, order_id: uuid.UUID | str) -> Order:  # type: ignore[valid-type]
    """Cancel a NEW or PAID order, returning stock to products.

    Raises:
        NotFoundError: Order does not exist or belongs to someone else.
        ConflictError: Order is already COMPLETED or CANCELLED.
    """
    order = Order.objects.select_for_update().filter(pk=order_id, user=user).first()
    if order is None:
        from core.exceptions import NotFoundError

        raise NotFoundError(
            "Order not found.",
            code="ORDER_NOT_FOUND",
            details={"order_id": str(order_id)},
        )

    if order.status not in {OrderStatus.NEW, OrderStatus.PAID}:
        raise ConflictError(
            f"Cannot cancel an order in status '{order.status}'.",
            code="INVALID_ORDER_STATUS",
            details={"status": order.status},
        )

    # Return stock. Using F() here keeps the write atomic regardless of
    # concurrent consumers of the same product row.
    for item in order.items.all():
        Product.objects.filter(pk=item.product_id).update(stock=F("stock") + item.quantity)

    order.status = OrderStatus.CANCELLED
    order.save(update_fields=("status", "updated_at"))
    return order


@transaction.atomic
def order_change_status_admin(
    *,
    order: Order,
    new_status: str,
) -> Order:
    """Admin-initiated state transition.

    Allowed transitions (admin):
        - NEW → PAID, CANCELLED
        - PAID → COMPLETED, CANCELLED
        - COMPLETED / CANCELLED: terminal

    Cancellation from this path also returns stock.

    Raises:
        ConflictError: Transition is not allowed.
    """
    if new_status not in OrderStatus.values:
        raise ValidationError(
            f"Unknown status '{new_status}'.",
            code="INVALID_ORDER_STATUS",
            details={"status": new_status},
        )
    target = OrderStatus(new_status)
    current = OrderStatus(order.status)

    if target == current:
        return order  # idempotent no-op

    if target not in _ALLOWED_ADMIN_TRANSITIONS.get(current, set()):
        raise ConflictError(
            f"Cannot transition order from '{current}' to '{target}'.",
            code="INVALID_ORDER_TRANSITION",
            details={"from": current.value, "to": target.value},
        )

    if target == OrderStatus.CANCELLED:
        for item in order.items.all():
            Product.objects.filter(pk=item.product_id).update(stock=F("stock") + item.quantity)

    order.status = target
    order.save(update_fields=("status", "updated_at"))
    return order
