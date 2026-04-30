"""Tests for orders selectors."""

from __future__ import annotations

import pytest

from apps.orders.models import OrderStatus
from apps.orders.selectors import (
    order_get_by_id,
    order_get_for_user,
    order_list_for_user,
    user_has_purchased_product,
)
from apps.orders.services import (
    order_change_status_admin,
    order_create_from_cart,
    order_pay,
)

pytestmark = pytest.mark.django_db


class TestOrderSelectors:
    def test_list_for_user(
        self, filled_cart, valid_shipping, user_factory, product_factory
    ) -> None:
        user, *_ = filled_cart
        order_create_from_cart(user=user, shipping=valid_shipping)

        # Other user's order should not leak
        from apps.cart.services import cart_add_item

        other = user_factory(is_email_verified=True)
        p = product_factory()
        cart_add_item(user=other, product_id=p.pk, quantity=1)
        order_create_from_cart(user=other, shipping=valid_shipping)

        qs = order_list_for_user(user=user)
        assert qs.count() == 1
        assert qs.first().user_id == user.pk

    def test_get_for_user_enforces_ownership(
        self, filled_cart, valid_shipping, user_factory
    ) -> None:
        user, *_ = filled_cart
        order = order_create_from_cart(user=user, shipping=valid_shipping)

        assert order_get_for_user(order_id=order.pk, user=user) is not None

        other = user_factory(is_email_verified=True)
        assert order_get_for_user(order_id=order.pk, user=other) is None

    def test_get_by_id_no_ownership(self, filled_cart, valid_shipping) -> None:
        user, *_ = filled_cart
        order = order_create_from_cart(user=user, shipping=valid_shipping)
        assert order_get_by_id(order_id=order.pk) is not None


class TestUserHasPurchasedProduct:
    def test_true_when_completed_order_contains_product(self, filled_cart, valid_shipping) -> None:
        user, p1, _ = filled_cart
        order = order_create_from_cart(user=user, shipping=valid_shipping)
        order_pay(user=user, order_id=order.pk)
        order.refresh_from_db()
        order_change_status_admin(order=order, new_status=OrderStatus.COMPLETED.value)

        assert user_has_purchased_product(user=user, product_id=p1.pk) is True

    def test_false_when_order_not_completed(self, filled_cart, valid_shipping) -> None:
        user, p1, _ = filled_cart
        order = order_create_from_cart(user=user, shipping=valid_shipping)
        order_pay(user=user, order_id=order.pk)
        # Still PAID, not COMPLETED
        assert user_has_purchased_product(user=user, product_id=p1.pk) is False

    def test_false_when_no_orders(self, verified_user, product) -> None:
        assert user_has_purchased_product(user=verified_user, product_id=product.pk) is False
