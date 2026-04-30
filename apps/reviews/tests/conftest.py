"""Fixtures for the reviews test suite."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from apps.cart.services import cart_add_item
from apps.orders.models import OrderStatus
from apps.orders.services import (
    order_change_status_admin,
    order_create_from_cart,
    order_pay,
)
from apps.orders.tests.conftest import VALID_SHIPPING


@pytest.fixture
def completed_purchase(db) -> Callable:
    """Factory that marks ``user`` as having purchased ``product`` (COMPLETED).

    Walks the full order lifecycle: add to cart → create order → pay →
    admin-transition to COMPLETED. Returns the order for assertions.
    """

    def _complete(*, user, product, quantity: int = 1):
        cart_add_item(user=user, product_id=product.pk, quantity=quantity)
        order = order_create_from_cart(user=user, shipping=dict(VALID_SHIPPING))
        order_pay(user=user, order_id=order.pk)
        order.refresh_from_db()
        order_change_status_admin(order=order, new_status=OrderStatus.COMPLETED.value)
        order.refresh_from_db()
        return order

    return _complete
