"""Tests for order models."""

from __future__ import annotations

from decimal import Decimal

import pytest

from apps.orders.models import Order, OrderItem, OrderStatus

pytestmark = pytest.mark.django_db


class TestOrder:
    def test_default_status(self, user, product) -> None:
        order = Order.objects.create(
            user=user,
            total_amount=Decimal("100.00"),
            shipping_country="USA",
            shipping_city="SF",
            shipping_street="1 Market",
            shipping_postal_code="94103",
            contact_phone="+1",
        )
        assert order.status == OrderStatus.NEW

    def test_str(self, user) -> None:
        order = Order.objects.create(
            user=user,
            total_amount=Decimal("0"),
            shipping_country="A",
            shipping_city="B",
            shipping_street="C",
            shipping_postal_code="D",
            contact_phone="E",
        )
        assert "NEW" in str(order)


class TestOrderItem:
    def test_subtotal(self, user, product) -> None:
        order = Order.objects.create(
            user=user,
            total_amount=Decimal("0"),
            shipping_country="A",
            shipping_city="B",
            shipping_street="C",
            shipping_postal_code="D",
            contact_phone="E",
        )
        item = OrderItem.objects.create(
            order=order,
            product=product,
            product_name=product.name,
            price=Decimal("15.00"),
            quantity=3,
        )
        assert item.subtotal == Decimal("45.00")
