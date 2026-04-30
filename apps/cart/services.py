"""Business logic for the cart app.

All mutations go through these functions. Each entry point takes
keyword-only arguments and runs inside ``@transaction.atomic`` because
it touches more than one row (Cart + CartItem at minimum).
"""

from __future__ import annotations

import uuid

from django.contrib.auth import get_user_model
from django.db import transaction

from apps.cart.models import Cart, CartItem
from apps.catalog.models import Product
from core.exceptions import (
    InsufficientStockError,
    NotFoundError,
    ValidationError,
)

User = get_user_model()


# --------------------------------------------------------------------------- #
# Cart lifecycle
# --------------------------------------------------------------------------- #
@transaction.atomic
def cart_get_or_create(*, user: User) -> Cart:  # type: ignore[valid-type]
    """Return the user's cart, creating it on first access."""
    cart, _ = Cart.objects.get_or_create(user=user)
    return cart


@transaction.atomic
def cart_clear(*, user: User) -> Cart:  # type: ignore[valid-type]
    """Remove every item from the user's cart. Idempotent."""
    cart = cart_get_or_create(user=user)
    cart.items.all().delete()
    # Touch updated_at so clients can invalidate caches
    cart.save(update_fields=("updated_at",))
    return cart


# --------------------------------------------------------------------------- #
# Item operations
# --------------------------------------------------------------------------- #
def _get_active_product(*, product_id: uuid.UUID | str) -> Product:
    """Fetch an active product or raise ``NotFoundError``."""
    product = (
        Product.objects.select_related("category")
        .filter(pk=product_id, is_active=True, category__is_active=True)
        .first()
    )
    if product is None:
        raise NotFoundError(
            "Product not found or inactive.",
            code="PRODUCT_NOT_FOUND",
            details={"product_id": str(product_id)},
        )
    return product


def _check_stock(*, product: Product, requested: int) -> None:
    if requested > product.stock:
        raise InsufficientStockError(
            f"Not enough stock for '{product.name}'.",
            details={
                "product_id": str(product.pk),
                "requested": requested,
                "available": product.stock,
            },
        )


@transaction.atomic
def cart_add_item(
    *,
    user: User,  # type: ignore[valid-type]
    product_id: uuid.UUID | str,
    quantity: int,
) -> CartItem:
    """Add a product to the cart or increase its quantity.

    If the product is already in the cart, the quantities are summed.
    Stock is validated against the *resulting* total.

    Raises:
        ValidationError: Quantity < 1.
        NotFoundError: Product does not exist / is inactive.
        InsufficientStockError: Not enough stock to satisfy the total.
    """
    if quantity < 1:
        raise ValidationError(
            "Quantity must be at least 1.",
            code="INVALID_QUANTITY",
            details={"quantity": quantity},
        )

    product = _get_active_product(product_id=product_id)
    cart = cart_get_or_create(user=user)

    existing = cart.items.filter(product=product).first()
    new_total = (existing.quantity if existing else 0) + quantity
    _check_stock(product=product, requested=new_total)

    if existing is None:
        item = CartItem.objects.create(cart=cart, product=product, quantity=quantity)
    else:
        existing.quantity = new_total
        existing.save(update_fields=("quantity", "updated_at"))
        item = existing

    cart.save(update_fields=("updated_at",))
    return item


@transaction.atomic
def cart_update_item_quantity(
    *,
    user: User,  # type: ignore[valid-type]
    item_id: uuid.UUID | str,
    quantity: int,
) -> CartItem:
    """Set a cart item's quantity to an absolute value.

    Raises:
        ValidationError: ``quantity < 1``.
        NotFoundError: Item does not exist or belongs to another user.
        InsufficientStockError: Requested quantity exceeds stock.
    """
    if quantity < 1:
        raise ValidationError(
            "Quantity must be at least 1. Use DELETE to remove an item.",
            code="INVALID_QUANTITY",
            details={"quantity": quantity},
        )

    item = (
        CartItem.objects.select_related("cart", "product")
        .filter(pk=item_id, cart__user=user)
        .first()
    )
    if item is None:
        raise NotFoundError(
            "Cart item not found.",
            code="CART_ITEM_NOT_FOUND",
            details={"item_id": str(item_id)},
        )

    # Refresh product to catch deactivation / stock changes since it was added.
    product = _get_active_product(product_id=item.product_id)
    _check_stock(product=product, requested=quantity)

    item.quantity = quantity
    item.save(update_fields=("quantity", "updated_at"))
    item.cart.save(update_fields=("updated_at",))
    return item


@transaction.atomic
def cart_remove_item(
    *,
    user: User,  # type: ignore[valid-type]
    item_id: uuid.UUID | str,
) -> None:
    """Delete a single cart item owned by ``user``.

    Raises:
        NotFoundError: Item does not exist or belongs to another user.
    """
    item = CartItem.objects.filter(pk=item_id, cart__user=user).first()
    if item is None:
        raise NotFoundError(
            "Cart item not found.",
            code="CART_ITEM_NOT_FOUND",
            details={"item_id": str(item_id)},
        )
    cart = item.cart
    item.delete()
    cart.save(update_fields=("updated_at",))
