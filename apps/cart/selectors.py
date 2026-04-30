"""Read queries for the cart domain."""

from __future__ import annotations

import uuid

from django.contrib.auth import get_user_model

from apps.cart.models import Cart, CartItem

User = get_user_model()


def cart_get_for_user(*, user: User) -> Cart | None:  # type: ignore[valid-type]
    """Return the user's cart, or ``None`` if none exists yet."""
    return Cart.objects.filter(user=user).prefetch_related("items__product__category").first()


def cart_item_get(*, item_id: uuid.UUID | str, user: User) -> CartItem | None:  # type: ignore[valid-type]
    """Return a cart item scoped to ``user`` (ownership check baked in)."""
    return (
        CartItem.objects.select_related("cart", "product")
        .filter(pk=item_id, cart__user=user)
        .first()
    )
