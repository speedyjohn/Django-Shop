"""Fixtures for cart tests.

Reuses the global ``user``, ``verified_user``, ``staff_user``,
``client_for`` fixtures defined in the root ``conftest.py`` plus
``product``, ``product_factory``, ``category_factory`` from
``apps/catalog/tests/conftest.py``.
"""

from __future__ import annotations

from typing import Any

import pytest

from apps.cart.models import Cart, CartItem
from apps.cart.services import cart_add_item


@pytest.fixture
def cart_for(db) -> Any:
    """Factory that returns a fresh (empty) cart for a given user."""

    def _build(user: Any) -> Cart:
        cart, _ = Cart.objects.get_or_create(user=user)
        return cart

    return _build


@pytest.fixture
def cart_with_item(db, user, product) -> tuple[Cart, CartItem]:
    """Return ``(cart, item)`` for a user with one line item, qty=1."""
    item = cart_add_item(user=user, product_id=product.pk, quantity=1)
    return item.cart, item
