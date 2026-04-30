"""Fixtures for the orders test suite."""

from __future__ import annotations

from typing import Any

import pytest

from apps.cart.services import cart_add_item

VALID_SHIPPING = {
    "shipping_country": "USA",
    "shipping_city": "San Francisco",
    "shipping_street": "123 Market St",
    "shipping_postal_code": "94103",
    "contact_phone": "+1-555-0100",
}


@pytest.fixture
def valid_shipping() -> dict[str, Any]:
    return dict(VALID_SHIPPING)


@pytest.fixture
def filled_cart(verified_user, product_factory):
    """A verified user with two products in the cart."""
    p1 = product_factory(name="Laptop", price="1000.00", stock=5)
    p2 = product_factory(name="Mouse", price="25.00", stock=20)
    cart_add_item(user=verified_user, product_id=p1.pk, quantity=1)
    cart_add_item(user=verified_user, product_id=p2.pk, quantity=2)
    return verified_user, p1, p2
