"""Tests for cart services."""

from __future__ import annotations

import pytest

from apps.cart.models import Cart, CartItem
from apps.cart.services import (
    cart_add_item,
    cart_clear,
    cart_get_or_create,
    cart_remove_item,
    cart_update_item_quantity,
)
from core.exceptions import (
    InsufficientStockError,
    NotFoundError,
    ValidationError,
)

pytestmark = pytest.mark.django_db


# --------------------------------------------------------------------------- #
# Cart lifecycle
# --------------------------------------------------------------------------- #
class TestCartGetOrCreate:
    def test_creates_on_first_call(self, user) -> None:
        assert Cart.objects.filter(user=user).count() == 0
        cart = cart_get_or_create(user=user)
        assert cart.pk is not None
        assert cart.user_id == user.pk

    def test_idempotent(self, user) -> None:
        cart_1 = cart_get_or_create(user=user)
        cart_2 = cart_get_or_create(user=user)
        assert cart_1.pk == cart_2.pk


class TestCartClear:
    def test_empties_cart(self, user, product_factory) -> None:
        p1 = product_factory()
        p2 = product_factory()
        cart_add_item(user=user, product_id=p1.pk, quantity=1)
        cart_add_item(user=user, product_id=p2.pk, quantity=2)
        assert CartItem.objects.filter(cart__user=user).count() == 2

        cart_clear(user=user)
        assert CartItem.objects.filter(cart__user=user).count() == 0

    def test_idempotent_on_empty_cart(self, user) -> None:
        cart_clear(user=user)  # no crash
        cart_clear(user=user)


# --------------------------------------------------------------------------- #
# Add item
# --------------------------------------------------------------------------- #
class TestCartAddItem:
    def test_creates_item(self, user, product) -> None:
        item = cart_add_item(user=user, product_id=product.pk, quantity=2)
        assert item.quantity == 2
        assert item.product_id == product.pk

    def test_second_add_sums_quantity(self, user, product) -> None:
        cart_add_item(user=user, product_id=product.pk, quantity=1)
        item = cart_add_item(user=user, product_id=product.pk, quantity=3)
        assert item.quantity == 4
        assert CartItem.objects.filter(cart__user=user, product=product).count() == 1

    def test_rejects_zero_quantity(self, user, product) -> None:
        with pytest.raises(ValidationError) as exc:
            cart_add_item(user=user, product_id=product.pk, quantity=0)
        assert exc.value.code == "INVALID_QUANTITY"

    def test_rejects_negative_quantity(self, user, product) -> None:
        with pytest.raises(ValidationError):
            cart_add_item(user=user, product_id=product.pk, quantity=-1)

    def test_rejects_missing_product(self, user) -> None:
        with pytest.raises(NotFoundError) as exc:
            cart_add_item(
                user=user,
                product_id="00000000-0000-0000-0000-000000000000",
                quantity=1,
            )
        assert exc.value.code == "PRODUCT_NOT_FOUND"

    def test_rejects_inactive_product(self, user, product_factory) -> None:
        p = product_factory(is_active=False)
        with pytest.raises(NotFoundError):
            cart_add_item(user=user, product_id=p.pk, quantity=1)

    def test_rejects_product_in_inactive_category(
        self, user, category_factory, product_factory
    ) -> None:
        cat = category_factory(is_active=False)
        p = product_factory(category=cat)
        with pytest.raises(NotFoundError):
            cart_add_item(user=user, product_id=p.pk, quantity=1)

    def test_rejects_insufficient_stock(self, user, product_factory) -> None:
        p = product_factory(stock=2)
        with pytest.raises(InsufficientStockError) as exc:
            cart_add_item(user=user, product_id=p.pk, quantity=5)
        assert exc.value.code == "INSUFFICIENT_STOCK"
        assert exc.value.details["requested"] == 5
        assert exc.value.details["available"] == 2

    def test_rejects_when_sum_exceeds_stock(self, user, product_factory) -> None:
        p = product_factory(stock=3)
        cart_add_item(user=user, product_id=p.pk, quantity=2)
        with pytest.raises(InsufficientStockError):
            cart_add_item(user=user, product_id=p.pk, quantity=2)  # would be 4 > 3


# --------------------------------------------------------------------------- #
# Update item
# --------------------------------------------------------------------------- #
class TestCartUpdateItem:
    def test_sets_absolute_quantity(self, user, product_factory) -> None:
        p = product_factory(stock=10)
        item = cart_add_item(user=user, product_id=p.pk, quantity=2)
        updated = cart_update_item_quantity(user=user, item_id=item.pk, quantity=5)
        assert updated.quantity == 5

    def test_rejects_missing_item(self, user) -> None:
        with pytest.raises(NotFoundError) as exc:
            cart_update_item_quantity(
                user=user,
                item_id="00000000-0000-0000-0000-000000000000",
                quantity=1,
            )
        assert exc.value.code == "CART_ITEM_NOT_FOUND"

    def test_rejects_other_users_item(self, user, user_factory, product_factory) -> None:
        p = product_factory(stock=10)
        item = cart_add_item(user=user, product_id=p.pk, quantity=1)
        other = user_factory()
        with pytest.raises(NotFoundError):
            cart_update_item_quantity(user=other, item_id=item.pk, quantity=5)

    def test_rejects_zero_quantity(self, user, product) -> None:
        item = cart_add_item(user=user, product_id=product.pk, quantity=1)
        with pytest.raises(ValidationError) as exc:
            cart_update_item_quantity(user=user, item_id=item.pk, quantity=0)
        assert exc.value.code == "INVALID_QUANTITY"

    def test_rejects_exceeding_stock(self, user, product_factory) -> None:
        p = product_factory(stock=3)
        item = cart_add_item(user=user, product_id=p.pk, quantity=1)
        with pytest.raises(InsufficientStockError):
            cart_update_item_quantity(user=user, item_id=item.pk, quantity=10)

    def test_rejects_if_product_deactivated(self, user, product_factory) -> None:
        p = product_factory(stock=10)
        item = cart_add_item(user=user, product_id=p.pk, quantity=1)
        p.is_active = False
        p.save(update_fields=("is_active",))
        with pytest.raises(NotFoundError):
            cart_update_item_quantity(user=user, item_id=item.pk, quantity=2)


# --------------------------------------------------------------------------- #
# Remove item
# --------------------------------------------------------------------------- #
class TestCartRemoveItem:
    def test_deletes(self, user, product) -> None:
        item = cart_add_item(user=user, product_id=product.pk, quantity=1)
        cart_remove_item(user=user, item_id=item.pk)
        assert not CartItem.objects.filter(pk=item.pk).exists()

    def test_missing_item(self, user) -> None:
        with pytest.raises(NotFoundError):
            cart_remove_item(user=user, item_id="00000000-0000-0000-0000-000000000000")

    def test_cannot_remove_other_users_item(self, user, user_factory, product) -> None:
        item = cart_add_item(user=user, product_id=product.pk, quantity=1)
        other = user_factory()
        with pytest.raises(NotFoundError):
            cart_remove_item(user=other, item_id=item.pk)
