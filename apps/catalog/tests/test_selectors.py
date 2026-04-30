"""Tests for catalog selectors."""

from __future__ import annotations

import pytest

from apps.catalog.selectors import (
    category_get_by_slug,
    category_list_active,
    product_attributes_distinct,
    product_get_by_slug,
    product_list_public,
)

pytestmark = pytest.mark.django_db


class TestCategorySelectors:
    def test_list_active_hides_inactive(self, category_factory) -> None:
        active = category_factory(is_active=True)
        inactive = category_factory(is_active=False)
        qs = category_list_active()
        pks = {c.pk for c in qs}
        assert active.pk in pks
        assert inactive.pk not in pks

    def test_get_by_slug(self, category) -> None:
        assert category_get_by_slug(slug=category.slug) == category

    def test_get_by_slug_missing(self) -> None:
        assert category_get_by_slug(slug="nope") is None

    def test_get_by_slug_inactive_hidden(self, category_factory) -> None:
        c = category_factory(is_active=False)
        assert category_get_by_slug(slug=c.slug) is None
        assert category_get_by_slug(slug=c.slug, only_active=False) == c


class TestProductSelectors:
    def test_list_public_hides_inactive_products(self, product_factory) -> None:
        active = product_factory(is_active=True)
        inactive = product_factory(is_active=False)
        pks = {p.pk for p in product_list_public()}
        assert active.pk in pks
        assert inactive.pk not in pks

    def test_list_public_hides_products_in_inactive_categories(
        self, product_factory, category_factory
    ) -> None:
        inactive_cat = category_factory(is_active=False)
        hidden = product_factory(category=inactive_cat)
        visible = product_factory()
        pks = {p.pk for p in product_list_public()}
        assert hidden.pk not in pks
        assert visible.pk in pks

    def test_get_by_slug_visible(self, product) -> None:
        found = product_get_by_slug(slug=product.slug)
        assert found is not None
        assert found.pk == product.pk

    def test_get_by_slug_inactive_hidden(self, product_factory) -> None:
        p = product_factory(is_active=False)
        assert product_get_by_slug(slug=p.slug) is None
        assert product_get_by_slug(slug=p.slug, only_visible=False) is not None

    def test_attributes_distinct(self, product_factory) -> None:
        product_factory(attributes={"ram": "8GB"})
        product_factory(attributes={"ram": "16GB"})
        product_factory(attributes={"ram": "16GB"})
        product_factory(attributes={"cpu": "M3"})
        values = product_attributes_distinct(key="ram")
        assert values == ["16GB", "8GB"]
