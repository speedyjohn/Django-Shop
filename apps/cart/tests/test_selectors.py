"""Tests for cart selectors."""

from __future__ import annotations

import pytest

from apps.cart.selectors import cart_get_for_user, cart_item_get
from apps.cart.services import cart_add_item

pytestmark = pytest.mark.django_db


class TestCartGetForUser:
    def test_returns_none_for_empty(self, user) -> None:
        assert cart_get_for_user(user=user) is None

    def test_returns_cart(self, user, product) -> None:
        cart_add_item(user=user, product_id=product.pk, quantity=1)
        found = cart_get_for_user(user=user)
        assert found is not None
        assert found.user_id == user.pk


class TestCartItemGet:
    def test_returns_own_item(self, user, product) -> None:
        item = cart_add_item(user=user, product_id=product.pk, quantity=1)
        assert cart_item_get(item_id=item.pk, user=user) == item

    def test_does_not_return_other_users_item(self, user, user_factory, product) -> None:
        item = cart_add_item(user=user, product_id=product.pk, quantity=1)
        other = user_factory()
        assert cart_item_get(item_id=item.pk, user=other) is None

    def test_missing_returns_none(self, user) -> None:
        assert cart_item_get(item_id="00000000-0000-0000-0000-000000000000", user=user) is None
