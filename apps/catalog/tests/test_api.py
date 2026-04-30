"""API-level tests for the catalog app.

Exercises every public and admin endpoint, including filters and
ordering on ``GET /products/``.
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from rest_framework import status
from rest_framework.test import APIClient

from apps.catalog.models import Category, Product

pytestmark = pytest.mark.django_db


# =========================================================================== #
# GET /categories/
# =========================================================================== #
class TestCategoryList:
    url = "/api/v1/categories/"

    def test_lists_active_categories(self, api_client: APIClient, category_factory) -> None:
        active_1 = category_factory(name="Laptops", slug="laptops", is_active=True)
        active_2 = category_factory(name="Phones", slug="phones", is_active=True)
        category_factory(name="Legacy", slug="legacy", is_active=False)

        resp = api_client.get(self.url)
        assert resp.status_code == status.HTTP_200_OK
        slugs = {item["slug"] for item in resp.json()}
        assert slugs == {active_1.slug, active_2.slug}


class TestCategoryDetail:
    def test_returns_category(self, api_client: APIClient, category: Category) -> None:
        resp = api_client.get(f"/api/v1/categories/{category.slug}/")
        assert resp.status_code == status.HTTP_200_OK
        assert resp.json()["slug"] == category.slug

    def test_missing_returns_404(self, api_client: APIClient) -> None:
        resp = api_client.get("/api/v1/categories/missing/")
        assert resp.status_code == status.HTTP_404_NOT_FOUND
        assert resp.json()["error"]["code"] == "CATEGORY_NOT_FOUND"


# =========================================================================== #
# GET /products/
# =========================================================================== #
class TestProductList:
    url = "/api/v1/products/"

    def test_returns_paginated(self, api_client: APIClient, product_factory) -> None:
        product_factory.create_batch(3)
        resp = api_client.get(self.url)
        assert resp.status_code == status.HTTP_200_OK
        body = resp.json()
        assert body["count"] == 3
        assert len(body["results"]) == 3

    def test_filter_by_category(
        self, api_client: APIClient, product_factory, category_factory
    ) -> None:
        cat_a = category_factory(slug="cat-a")
        cat_b = category_factory(slug="cat-b")
        product_factory(category=cat_a)
        product_factory(category=cat_a)
        product_factory(category=cat_b)

        resp = api_client.get(self.url, {"category": "cat-a"})
        assert resp.status_code == status.HTTP_200_OK
        assert resp.json()["count"] == 2

    def test_filter_by_price_range(self, api_client: APIClient, product_factory) -> None:
        product_factory(price=Decimal("50"))
        product_factory(price=Decimal("150"))
        product_factory(price=Decimal("500"))

        resp = api_client.get(self.url, {"price_min": 100, "price_max": 400})
        assert resp.json()["count"] == 1

    def test_search_by_name(self, api_client: APIClient, product_factory) -> None:
        product_factory(name="MacBook Pro")
        product_factory(name="Dell XPS")
        resp = api_client.get(self.url, {"search": "macbook"})
        assert resp.json()["count"] == 1
        assert "MacBook" in resp.json()["results"][0]["name"]

    def test_ordering_by_price_asc(self, api_client: APIClient, product_factory) -> None:
        product_factory(name="C", price=Decimal("300"))
        product_factory(name="A", price=Decimal("100"))
        product_factory(name="B", price=Decimal("200"))
        resp = api_client.get(self.url, {"ordering": "price"})
        prices = [Decimal(item["price"]) for item in resp.json()["results"]]
        assert prices == sorted(prices)

    def test_filter_by_attribute(self, api_client: APIClient, product_factory) -> None:
        product_factory(attributes={"ram": "16GB"})
        product_factory(attributes={"ram": "8GB"})
        product_factory(attributes={"ram": "16GB", "cpu": "M3"})
        resp = api_client.get(self.url, {"attributes__ram": "16GB"})
        assert resp.json()["count"] == 2

    def test_hides_inactive(self, api_client: APIClient, product_factory) -> None:
        product_factory(is_active=True)
        product_factory(is_active=False)
        resp = api_client.get(self.url)
        assert resp.json()["count"] == 1


class TestProductDetail:
    def test_returns_product(self, api_client: APIClient, product: Product) -> None:
        resp = api_client.get(f"/api/v1/products/{product.slug}/")
        assert resp.status_code == status.HTTP_200_OK
        body = resp.json()
        assert body["slug"] == product.slug
        assert body["category"]["slug"] == product.category.slug

    def test_missing_returns_404(self, api_client: APIClient) -> None:
        resp = api_client.get("/api/v1/products/missing/")
        assert resp.status_code == status.HTTP_404_NOT_FOUND
        assert resp.json()["error"]["code"] == "PRODUCT_NOT_FOUND"

    def test_inactive_returns_404(self, api_client: APIClient, product_factory) -> None:
        p = product_factory(is_active=False)
        resp = api_client.get(f"/api/v1/products/{p.slug}/")
        assert resp.status_code == status.HTTP_404_NOT_FOUND


# =========================================================================== #
# Admin endpoints
# =========================================================================== #
class TestAdminCategoryEndpoints:
    def test_create_requires_admin(self, client_for, user) -> None:
        resp = client_for(user).post(
            "/api/v1/admin/categories/",
            {"name": "Laptops"},
            format="json",
        )
        assert resp.status_code == status.HTTP_403_FORBIDDEN

    def test_create_as_admin(self, client_for, staff_user) -> None:
        resp = client_for(staff_user).post(
            "/api/v1/admin/categories/",
            {"name": "Laptops"},
            format="json",
        )
        assert resp.status_code == status.HTTP_201_CREATED
        assert resp.json()["slug"] == "laptops"

    def test_patch_as_admin(self, client_for, staff_user, category: Category) -> None:
        resp = client_for(staff_user).patch(
            f"/api/v1/admin/categories/{category.pk}/",
            {"name": "Renamed"},
            format="json",
        )
        assert resp.status_code == status.HTTP_200_OK
        assert resp.json()["name"] == "Renamed"

    def test_delete_as_admin_soft_deletes(self, client_for, staff_user, category: Category) -> None:
        resp = client_for(staff_user).delete(f"/api/v1/admin/categories/{category.pk}/")
        assert resp.status_code == status.HTTP_204_NO_CONTENT
        category.refresh_from_db()
        assert category.is_active is False

    def test_create_duplicate_name_returns_409(
        self, client_for, staff_user, category: Category
    ) -> None:
        resp = client_for(staff_user).post(
            "/api/v1/admin/categories/",
            {"name": category.name},
            format="json",
        )
        assert resp.status_code == status.HTTP_409_CONFLICT
        assert resp.json()["error"]["code"] == "CATEGORY_NAME_TAKEN"


class TestAdminProductEndpoints:
    def test_create_requires_admin(self, client_for, user, category: Category) -> None:
        resp = client_for(user).post(
            "/api/v1/admin/products/",
            {
                "category_id": str(category.pk),
                "name": "X",
                "price": "10.00",
            },
            format="json",
        )
        assert resp.status_code == status.HTTP_403_FORBIDDEN

    def test_create_as_admin(self, client_for, staff_user, category: Category) -> None:
        resp = client_for(staff_user).post(
            "/api/v1/admin/products/",
            {
                "category_id": str(category.pk),
                "name": "MacBook Pro",
                "price": "2499.00",
                "stock": 5,
                "attributes": {"ram": "16GB"},
            },
            format="json",
        )
        assert resp.status_code == status.HTTP_201_CREATED
        assert resp.json()["slug"] == "macbook-pro"

    def test_create_unknown_category_returns_404(self, client_for, staff_user) -> None:
        resp = client_for(staff_user).post(
            "/api/v1/admin/products/",
            {
                "category_id": "00000000-0000-0000-0000-000000000000",
                "name": "Ghost",
                "price": "10.00",
            },
            format="json",
        )
        assert resp.status_code == status.HTTP_404_NOT_FOUND
        assert resp.json()["error"]["code"] == "CATEGORY_NOT_FOUND"

    def test_patch_as_admin(self, client_for, staff_user, product: Product) -> None:
        resp = client_for(staff_user).patch(
            f"/api/v1/admin/products/{product.pk}/",
            {"price": "199.00", "stock": 99},
            format="json",
        )
        assert resp.status_code == status.HTTP_200_OK
        body = resp.json()
        assert body["price"] == "199.00"
        assert body["stock"] == 99

    def test_delete_soft_deletes(self, client_for, staff_user, product: Product) -> None:
        resp = client_for(staff_user).delete(f"/api/v1/admin/products/{product.pk}/")
        assert resp.status_code == status.HTTP_204_NO_CONTENT
        product.refresh_from_db()
        assert product.is_active is False

    def test_patch_missing_returns_404(self, client_for, staff_user) -> None:
        resp = client_for(staff_user).patch(
            "/api/v1/admin/products/00000000-0000-0000-0000-000000000000/",
            {"stock": 1},
            format="json",
        )
        assert resp.status_code == status.HTTP_404_NOT_FOUND
