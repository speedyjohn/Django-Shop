"""Tests for cart models."""

from __future__ import annotations

from decimal import Decimal

import pytest
from django.db.utils import IntegrityError

from apps.cart.models import Cart, CartItem

pytestmark = pytest.mark.django_db


class TestCart:
    def test_one_cart_per_user(self, user, cart_for) -> None:
        cart_for(user)
        with pytest.raises(IntegrityError):
            Cart.objects.create(user=user)

    def test_total_is_zero_when_empty(self, user, cart_for) -> None:
        cart = cart_for(user)
        assert cart.total == Decimal("0")
        assert cart.total_items == 0

    def test_totals(self, user, cart_for, product_factory) -> None:
        cart = cart_for(user)
        p1 = product_factory(price=Decimal("10.00"))
        p2 = product_factory(price=Decimal("5.00"))
        CartItem.objects.create(cart=cart, product=p1, quantity=2)
        CartItem.objects.create(cart=cart, product=p2, quantity=3)
        assert cart.total == Decimal("35.00")
        assert cart.total_items == 5


class TestCartItem:
    def test_unique_cart_product(self, user, cart_for, product) -> None:
        cart = cart_for(user)
        CartItem.objects.create(cart=cart, product=product, quantity=1)
        with pytest.raises(IntegrityError):
            CartItem.objects.create(cart=cart, product=product, quantity=2)

    def test_subtotal(self, user, cart_for, product_factory) -> None:
        cart = cart_for(user)
        p = product_factory(price=Decimal("12.50"))
        item = CartItem.objects.create(cart=cart, product=p, quantity=4)
        assert item.subtotal == Decimal("50.00")
