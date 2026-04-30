"""Tests for orders services.

These tests cover the happy path and every edge case of the order
state machine and stock handling.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from apps.cart.services import cart_add_item
from apps.catalog.models import Product
from apps.orders.models import Order, OrderStatus
from apps.orders.services import (
    order_cancel,
    order_change_status_admin,
    order_create_from_cart,
    order_pay,
)
from core.exceptions import (
    ConflictError,
    InsufficientStockError,
    NotFoundError,
    PermissionDeniedError,
    ValidationError,
)

pytestmark = pytest.mark.django_db


# =========================================================================== #
# order_create_from_cart
# =========================================================================== #
class TestOrderCreateFromCart:
    def test_happy_path(self, filled_cart, valid_shipping) -> None:
        user, p1, p2 = filled_cart
        stock_before_p1 = p1.stock
        stock_before_p2 = p2.stock

        order = order_create_from_cart(user=user, shipping=valid_shipping)

        assert order.status == OrderStatus.NEW
        # total = 1*1000 + 2*25 = 1050
        assert order.total_amount == Decimal("1050.00")
        assert order.items.count() == 2
        assert order.shipping_country == "USA"

        p1.refresh_from_db()
        p2.refresh_from_db()
        assert p1.stock == stock_before_p1 - 1
        assert p2.stock == stock_before_p2 - 2

        # Cart must be empty afterwards
        from apps.cart.models import CartItem

        assert CartItem.objects.filter(cart__user=user).count() == 0

    def test_snapshots_name_and_price(self, filled_cart, valid_shipping) -> None:
        user, p1, _ = filled_cart
        order = order_create_from_cart(user=user, shipping=valid_shipping)

        # Mutate the product afterwards — snapshot must not change
        Product.objects.filter(pk=p1.pk).update(name="Different name", price=Decimal("1.00"))

        item = order.items.filter(product=p1).first()
        assert item is not None
        assert item.product_name == "Laptop"
        assert item.price == Decimal("1000.00")

    def test_rejects_unverified_user(self, user, product, valid_shipping) -> None:
        cart_add_item(user=user, product_id=product.pk, quantity=1)
        with pytest.raises(PermissionDeniedError) as exc:
            order_create_from_cart(user=user, shipping=valid_shipping)
        assert exc.value.code == "EMAIL_NOT_VERIFIED"

    def test_rejects_empty_cart(self, verified_user, valid_shipping) -> None:
        with pytest.raises(ValidationError) as exc:
            order_create_from_cart(user=verified_user, shipping=valid_shipping)
        assert exc.value.code == "EMPTY_CART"

    def test_rejects_missing_shipping(self, filled_cart) -> None:
        user, *_ = filled_cart
        with pytest.raises(ValidationError) as exc:
            order_create_from_cart(
                user=user,
                shipping={"shipping_country": "", "shipping_city": "SF"},
            )
        assert exc.value.code == "INVALID_SHIPPING"
        assert "missing_fields" in exc.value.details

    def test_rejects_if_stock_dropped_after_add(
        self, verified_user, product_factory, valid_shipping
    ) -> None:
        p = product_factory(stock=5)
        cart_add_item(user=verified_user, product_id=p.pk, quantity=3)
        # Simulate concurrent consumption: stock drops below cart qty.
        Product.objects.filter(pk=p.pk).update(stock=1)

        with pytest.raises(InsufficientStockError) as exc:
            order_create_from_cart(user=verified_user, shipping=valid_shipping)
        assert exc.value.details["requested"] == 3
        assert exc.value.details["available"] == 1

    def test_rejects_if_product_deactivated(
        self, verified_user, product_factory, valid_shipping
    ) -> None:
        p = product_factory(stock=5)
        cart_add_item(user=verified_user, product_id=p.pk, quantity=1)
        Product.objects.filter(pk=p.pk).update(is_active=False)

        with pytest.raises(ValidationError) as exc:
            order_create_from_cart(user=verified_user, shipping=valid_shipping)
        assert exc.value.code == "PRODUCT_UNAVAILABLE"


# =========================================================================== #
# order_pay (NEW -> PAID)
# =========================================================================== #
class TestOrderPay:
    def test_happy_path(self, filled_cart, valid_shipping) -> None:
        user, *_ = filled_cart
        order = order_create_from_cart(user=user, shipping=valid_shipping)

        paid = order_pay(user=user, order_id=order.pk)
        assert paid.status == OrderStatus.PAID

    def test_cannot_pay_paid_order(self, filled_cart, valid_shipping) -> None:
        user, *_ = filled_cart
        order = order_create_from_cart(user=user, shipping=valid_shipping)
        order_pay(user=user, order_id=order.pk)
        with pytest.raises(ConflictError) as exc:
            order_pay(user=user, order_id=order.pk)
        assert exc.value.code == "INVALID_ORDER_STATUS"

    def test_missing_order(self, verified_user) -> None:
        with pytest.raises(NotFoundError):
            order_pay(user=verified_user, order_id="00000000-0000-0000-0000-000000000000")

    def test_other_users_order_returns_404(self, filled_cart, valid_shipping, user_factory) -> None:
        owner, *_ = filled_cart
        order = order_create_from_cart(user=owner, shipping=valid_shipping)
        other = user_factory(is_email_verified=True)
        with pytest.raises(NotFoundError):
            order_pay(user=other, order_id=order.pk)


# =========================================================================== #
# order_cancel (NEW/PAID -> CANCELLED, returns stock)
# =========================================================================== #
class TestOrderCancel:
    def test_cancel_new_returns_stock(self, filled_cart, valid_shipping) -> None:
        user, p1, p2 = filled_cart
        stock_p1, stock_p2 = p1.stock, p2.stock
        order = order_create_from_cart(user=user, shipping=valid_shipping)

        cancelled = order_cancel(user=user, order_id=order.pk)
        assert cancelled.status == OrderStatus.CANCELLED

        p1.refresh_from_db()
        p2.refresh_from_db()
        # Stock should be restored to the original values
        assert p1.stock == stock_p1
        assert p2.stock == stock_p2

    def test_cancel_paid_also_returns_stock(self, filled_cart, valid_shipping) -> None:
        user, p1, _ = filled_cart
        original_stock = p1.stock
        order = order_create_from_cart(user=user, shipping=valid_shipping)
        order_pay(user=user, order_id=order.pk)

        order_cancel(user=user, order_id=order.pk)
        p1.refresh_from_db()
        assert p1.stock == original_stock

    def test_cannot_cancel_completed(self, filled_cart, valid_shipping) -> None:
        user, *_ = filled_cart
        order = order_create_from_cart(user=user, shipping=valid_shipping)
        order_pay(user=user, order_id=order.pk)
        order.refresh_from_db()
        order_change_status_admin(order=order, new_status=OrderStatus.COMPLETED.value)
        order.refresh_from_db()

        with pytest.raises(ConflictError) as exc:
            order_cancel(user=user, order_id=order.pk)
        assert exc.value.code == "INVALID_ORDER_STATUS"

    def test_cannot_cancel_cancelled(self, filled_cart, valid_shipping) -> None:
        user, *_ = filled_cart
        order = order_create_from_cart(user=user, shipping=valid_shipping)
        order_cancel(user=user, order_id=order.pk)

        with pytest.raises(ConflictError):
            order_cancel(user=user, order_id=order.pk)


# =========================================================================== #
# order_change_status_admin
# =========================================================================== #
class TestAdminStatusTransitions:
    def _make_order(self, filled_cart, valid_shipping) -> Order:
        user, *_ = filled_cart
        return order_create_from_cart(user=user, shipping=valid_shipping)

    def test_new_to_paid(self, filled_cart, valid_shipping) -> None:
        order = self._make_order(filled_cart, valid_shipping)
        updated = order_change_status_admin(order=order, new_status=OrderStatus.PAID.value)
        assert updated.status == OrderStatus.PAID

    def test_paid_to_completed(self, filled_cart, valid_shipping) -> None:
        order = self._make_order(filled_cart, valid_shipping)
        order_pay(user=filled_cart[0], order_id=order.pk)
        order.refresh_from_db()
        updated = order_change_status_admin(order=order, new_status=OrderStatus.COMPLETED.value)
        assert updated.status == OrderStatus.COMPLETED

    def test_illegal_new_to_completed(self, filled_cart, valid_shipping) -> None:
        order = self._make_order(filled_cart, valid_shipping)
        with pytest.raises(ConflictError) as exc:
            order_change_status_admin(order=order, new_status=OrderStatus.COMPLETED.value)
        assert exc.value.code == "INVALID_ORDER_TRANSITION"

    def test_cannot_leave_completed(self, filled_cart, valid_shipping) -> None:
        order = self._make_order(filled_cart, valid_shipping)
        order_pay(user=filled_cart[0], order_id=order.pk)
        order.refresh_from_db()
        order_change_status_admin(order=order, new_status=OrderStatus.COMPLETED.value)
        order.refresh_from_db()
        with pytest.raises(ConflictError):
            order_change_status_admin(order=order, new_status=OrderStatus.CANCELLED.value)

    def test_admin_cancel_returns_stock(self, filled_cart, valid_shipping) -> None:
        _user, p1, _ = filled_cart
        original_stock = p1.stock
        order = self._make_order(filled_cart, valid_shipping)
        order_change_status_admin(order=order, new_status=OrderStatus.CANCELLED.value)
        p1.refresh_from_db()
        assert p1.stock == original_stock

    def test_idempotent_same_status(self, filled_cart, valid_shipping) -> None:
        order = self._make_order(filled_cart, valid_shipping)
        result = order_change_status_admin(order=order, new_status=OrderStatus.NEW.value)
        assert result.status == OrderStatus.NEW

    def test_unknown_status(self, filled_cart, valid_shipping) -> None:
        order = self._make_order(filled_cart, valid_shipping)
        with pytest.raises(ValidationError):
            order_change_status_admin(order=order, new_status="WEIRD")
