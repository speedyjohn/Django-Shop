"""API-level tests for all cart endpoints."""

from __future__ import annotations

from decimal import Decimal

import pytest
from rest_framework import status
from rest_framework.test import APIClient

from apps.cart.models import CartItem
from apps.cart.services import cart_add_item

pytestmark = pytest.mark.django_db


# --------------------------------------------------------------------------- #
# GET /cart/
# --------------------------------------------------------------------------- #
class TestCartGet:
    url = "/api/v1/cart/"

    def test_requires_auth(self, api_client: APIClient) -> None:
        resp = api_client.get(self.url)
        assert resp.status_code == status.HTTP_401_UNAUTHORIZED

    def test_returns_empty_cart_on_first_access(self, client_for, user) -> None:
        resp = client_for(user).get(self.url)
        assert resp.status_code == status.HTTP_200_OK
        body = resp.json()
        assert body["items"] == []
        assert Decimal(body["total"]) == Decimal("0.00")
        assert body["total_items"] == 0

    def test_returns_items(self, client_for, user, product_factory) -> None:
        p = product_factory(price=Decimal("12.50"), stock=10)
        cart_add_item(user=user, product_id=p.pk, quantity=4)
        resp = client_for(user).get(self.url)
        body = resp.json()
        assert len(body["items"]) == 1
        assert body["items"][0]["quantity"] == 4
        assert Decimal(body["items"][0]["subtotal"]) == Decimal("50.00")
        assert Decimal(body["total"]) == Decimal("50.00")


# --------------------------------------------------------------------------- #
# DELETE /cart/
# --------------------------------------------------------------------------- #
class TestCartClear:
    url = "/api/v1/cart/"

    def test_clears_items(self, client_for, user, product) -> None:
        cart_add_item(user=user, product_id=product.pk, quantity=2)
        resp = client_for(user).delete(self.url)
        assert resp.status_code == status.HTTP_204_NO_CONTENT
        assert CartItem.objects.filter(cart__user=user).count() == 0


# --------------------------------------------------------------------------- #
# POST /cart/items/
# --------------------------------------------------------------------------- #
class TestCartAddItem:
    url = "/api/v1/cart/items/"

    def test_adds_item(self, client_for, user, product) -> None:
        resp = client_for(user).post(
            self.url,
            {"product_id": str(product.pk), "quantity": 2},
            format="json",
        )
        assert resp.status_code == status.HTTP_201_CREATED
        body = resp.json()
        assert body["quantity"] == 2
        assert body["product"]["id"] == str(product.pk)

    def test_requires_auth(self, api_client: APIClient, product) -> None:
        resp = api_client.post(
            self.url,
            {"product_id": str(product.pk), "quantity": 1},
            format="json",
        )
        assert resp.status_code == status.HTTP_401_UNAUTHORIZED

    def test_product_not_found_returns_404(self, client_for, user) -> None:
        resp = client_for(user).post(
            self.url,
            {
                "product_id": "00000000-0000-0000-0000-000000000000",
                "quantity": 1,
            },
            format="json",
        )
        assert resp.status_code == status.HTTP_404_NOT_FOUND
        assert resp.json()["error"]["code"] == "PRODUCT_NOT_FOUND"

    def test_insufficient_stock_returns_400(self, client_for, user, product_factory) -> None:
        p = product_factory(stock=1)
        resp = client_for(user).post(
            self.url,
            {"product_id": str(p.pk), "quantity": 5},
            format="json",
        )
        assert resp.status_code == status.HTTP_400_BAD_REQUEST
        assert resp.json()["error"]["code"] == "INSUFFICIENT_STOCK"

    def test_zero_quantity_rejected_by_serializer(self, client_for, user, product) -> None:
        resp = client_for(user).post(
            self.url,
            {"product_id": str(product.pk), "quantity": 0},
            format="json",
        )
        assert resp.status_code == status.HTTP_400_BAD_REQUEST


# --------------------------------------------------------------------------- #
# PATCH /cart/items/{id}/
# --------------------------------------------------------------------------- #
class TestCartUpdateItem:
    def test_updates_quantity(self, client_for, user, product_factory) -> None:
        p = product_factory(stock=10)
        item = cart_add_item(user=user, product_id=p.pk, quantity=1)
        resp = client_for(user).patch(
            f"/api/v1/cart/items/{item.pk}/",
            {"quantity": 5},
            format="json",
        )
        assert resp.status_code == status.HTTP_200_OK
        assert resp.json()["quantity"] == 5

    def test_other_users_item_returns_404(self, client_for, user, user_factory, product) -> None:
        item = cart_add_item(user=user, product_id=product.pk, quantity=1)
        other = user_factory()
        resp = client_for(other).patch(
            f"/api/v1/cart/items/{item.pk}/",
            {"quantity": 3},
            format="json",
        )
        assert resp.status_code == status.HTTP_404_NOT_FOUND

    def test_exceeding_stock_returns_400(self, client_for, user, product_factory) -> None:
        p = product_factory(stock=2)
        item = cart_add_item(user=user, product_id=p.pk, quantity=1)
        resp = client_for(user).patch(
            f"/api/v1/cart/items/{item.pk}/",
            {"quantity": 10},
            format="json",
        )
        assert resp.status_code == status.HTTP_400_BAD_REQUEST
        assert resp.json()["error"]["code"] == "INSUFFICIENT_STOCK"


# --------------------------------------------------------------------------- #
# DELETE /cart/items/{id}/
# --------------------------------------------------------------------------- #
class TestCartDeleteItem:
    def test_deletes_item(self, client_for, user, product) -> None:
        item = cart_add_item(user=user, product_id=product.pk, quantity=1)
        resp = client_for(user).delete(f"/api/v1/cart/items/{item.pk}/")
        assert resp.status_code == status.HTTP_204_NO_CONTENT
        assert not CartItem.objects.filter(pk=item.pk).exists()

    def test_other_users_item_returns_404(self, client_for, user, user_factory, product) -> None:
        item = cart_add_item(user=user, product_id=product.pk, quantity=1)
        other = user_factory()
        resp = client_for(other).delete(f"/api/v1/cart/items/{item.pk}/")
        assert resp.status_code == status.HTTP_404_NOT_FOUND

    def test_requires_auth(self, api_client: APIClient) -> None:
        resp = api_client.delete("/api/v1/cart/items/00000000-0000-0000-0000-000000000000/")
        assert resp.status_code == status.HTTP_401_UNAUTHORIZED
