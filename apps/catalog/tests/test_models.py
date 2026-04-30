"""Tests for catalog models."""

from __future__ import annotations

from decimal import Decimal

import pytest
from django.db.utils import IntegrityError

from apps.catalog.models import Category, Product

pytestmark = pytest.mark.django_db


class TestCategory:
    def test_str(self, category: Category) -> None:
        assert str(category) == category.name

    def test_name_unique(self, category: Category) -> None:
        with pytest.raises(IntegrityError):
            Category.objects.create(name=category.name, slug="other-slug")

    def test_slug_unique(self, category: Category) -> None:
        with pytest.raises(IntegrityError):
            Category.objects.create(name="Other name", slug=category.slug)


class TestProduct:
    def test_defaults(self, product: Product) -> None:
        assert product.is_active is True
        assert product.price == Decimal("99.99")
        assert product.stock == 10
        assert product.attributes == {}

    def test_is_in_stock(self, product_factory) -> None:
        in_stock = product_factory(stock=5)
        out_of_stock = product_factory(stock=0)
        assert in_stock.is_in_stock is True
        assert out_of_stock.is_in_stock is False

    def test_slug_unique(self, product: Product, product_factory) -> None:
        with pytest.raises(IntegrityError):
            product_factory(slug=product.slug)

    def test_attributes_json(self, product_factory) -> None:
        p = product_factory(attributes={"ram": "16GB", "cpu": "M3"})
        p.refresh_from_db()
        assert p.attributes == {"ram": "16GB", "cpu": "M3"}
