"""Tests for catalog services."""

from __future__ import annotations

from decimal import Decimal

import pytest

from apps.catalog.models import Category, Product
from apps.catalog.services import (
    category_create,
    category_delete,
    category_update,
    product_create,
    product_delete,
    product_update,
)
from core.exceptions import ConflictError, NotFoundError, ValidationError

pytestmark = pytest.mark.django_db


class TestCategoryCreate:
    def test_creates_with_auto_slug(self) -> None:
        cat = category_create(name="Laptops & Accessories")
        assert cat.pk is not None
        assert cat.slug == "laptops-accessories"
        assert cat.is_active is True

    def test_duplicate_name_raises(self, category: Category) -> None:
        with pytest.raises(ConflictError) as exc:
            category_create(name=category.name)
        assert exc.value.code == "CATEGORY_NAME_TAKEN"

    def test_duplicate_slug_raises(self, category: Category) -> None:
        with pytest.raises(ConflictError) as exc:
            category_create(name="Totally Different Name", slug=category.slug)
        assert exc.value.code == "CATEGORY_SLUG_TAKEN"


class TestCategoryUpdateDelete:
    def test_update_fields(self, category: Category) -> None:
        updated = category_update(
            category=category,
            data={"name": "New Name", "is_active": False, "ignored": "x"},
        )
        assert updated.name == "New Name"
        assert updated.is_active is False

    def test_soft_delete(self, category: Category) -> None:
        assert category.is_active is True
        category_delete(category=category)
        category.refresh_from_db()
        assert category.is_active is False

    def test_soft_delete_idempotent(self, category: Category) -> None:
        category.is_active = False
        category.save(update_fields=("is_active",))
        category_delete(category=category)  # no crash


class TestProductCreate:
    def test_creates_with_auto_slug(self, category: Category) -> None:
        product = product_create(
            category_id=str(category.pk),
            name="MacBook Pro 16",
            price=Decimal("2499.00"),
            stock=5,
            attributes={"ram": "16GB"},
        )
        assert product.pk is not None
        assert product.slug == "macbook-pro-16"
        assert product.attributes == {"ram": "16GB"}

    def test_unknown_category(self) -> None:
        with pytest.raises(NotFoundError) as exc:
            product_create(
                category_id="00000000-0000-0000-0000-000000000000",
                name="Orphan",
                price=Decimal("10.00"),
            )
        assert exc.value.code == "CATEGORY_NOT_FOUND"

    def test_duplicate_slug(self, category: Category, product: Product) -> None:
        with pytest.raises(ConflictError) as exc:
            product_create(
                category_id=str(category.pk),
                name="Different Name",
                price=Decimal("10.00"),
                slug=product.slug,
            )
        assert exc.value.code == "PRODUCT_SLUG_TAKEN"


class TestProductUpdate:
    def test_updates_fields(self, product: Product) -> None:
        updated = product_update(
            product=product,
            data={"name": "Renamed", "price": Decimal("199.99"), "stock": 50},
        )
        assert updated.name == "Renamed"
        assert updated.price == Decimal("199.99")
        assert updated.stock == 50

    def test_rejects_negative_price(self, product: Product) -> None:
        with pytest.raises(ValidationError) as exc:
            product_update(product=product, data={"price": Decimal("-1.00")})
        assert exc.value.code == "INVALID_PRICE"

    def test_rejects_negative_stock(self, product: Product) -> None:
        with pytest.raises(ValidationError) as exc:
            product_update(product=product, data={"stock": -5})
        assert exc.value.code == "INVALID_STOCK"

    def test_change_category(self, product: Product, category_factory) -> None:
        new_category = category_factory()
        updated = product_update(
            product=product,
            data={"category_id": str(new_category.pk)},
        )
        assert updated.category_id == new_category.pk

    def test_change_category_unknown(self, product: Product) -> None:
        with pytest.raises(NotFoundError) as exc:
            product_update(
                product=product,
                data={"category_id": "00000000-0000-0000-0000-000000000000"},
            )
        assert exc.value.code == "CATEGORY_NOT_FOUND"

    def test_soft_delete(self, product: Product) -> None:
        product_delete(product=product)
        product.refresh_from_db()
        assert product.is_active is False
