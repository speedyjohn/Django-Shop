"""API-level tests for orders endpoints."""

from __future__ import annotations

from decimal import Decimal

import pytest
from rest_framework import status
from rest_framework.test import APIClient

from apps.cart.services import cart_add_item
from apps.orders.models import OrderStatus
from apps.orders.services import order_create_from_cart, order_pay

pytestmark = pytest.mark.django_db


# =========================================================================== #
# POST /orders/
# =========================================================================== #
class TestOrderCreate:
    url = "/api/v1/orders/"

    def test_happy_path(self, client_for, filled_cart, valid_shipping) -> None:
        user, *_ = filled_cart
        resp = client_for(user).post(self.url, valid_shipping, format="json")
        assert resp.status_code == status.HTTP_201_CREATED
        body = resp.json()
        assert body["status"] == OrderStatus.NEW
        assert Decimal(body["total_amount"]) == Decimal("1050.00")
        assert len(body["items"]) == 2

    def test_rejects_unverified_user(self, client_for, user, product, valid_shipping) -> None:
        cart_add_item(user=user, product_id=product.pk, quantity=1)
        resp = client_for(user).post(self.url, valid_shipping, format="json")
        assert resp.status_code == status.HTTP_403_FORBIDDEN
        assert resp.json()["error"]["code"] == "EMAIL_NOT_VERIFIED"

    def test_rejects_empty_cart(self, client_for, verified_user, valid_shipping) -> None:
        resp = client_for(verified_user).post(self.url, valid_shipping, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST
        assert resp.json()["error"]["code"] == "EMPTY_CART"

    def test_rejects_missing_shipping(self, client_for, filled_cart) -> None:
        user, *_ = filled_cart
        resp = client_for(user).post(self.url, {"shipping_country": "USA"}, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_requires_auth(self, api_client: APIClient, valid_shipping) -> None:
        resp = api_client.post(self.url, valid_shipping, format="json")
        assert resp.status_code == status.HTTP_401_UNAUTHORIZED


# =========================================================================== #
# GET /orders/ and GET /orders/{id}/
# =========================================================================== #
class TestOrderListDetail:
    def test_list_returns_own(self, client_for, filled_cart, valid_shipping) -> None:
        user, *_ = filled_cart
        order_create_from_cart(user=user, shipping=valid_shipping)
        resp = client_for(user).get("/api/v1/orders/")
        assert resp.status_code == status.HTTP_200_OK
        assert resp.json()["count"] == 1

    def test_detail_returns_own(self, client_for, filled_cart, valid_shipping) -> None:
        user, *_ = filled_cart
        order = order_create_from_cart(user=user, shipping=valid_shipping)
        resp = client_for(user).get(f"/api/v1/orders/{order.pk}/")
        assert resp.status_code == status.HTTP_200_OK
        assert resp.json()["id"] == str(order.pk)

    def test_detail_other_user_returns_404(
        self, client_for, filled_cart, valid_shipping, user_factory
    ) -> None:
        user, *_ = filled_cart
        order = order_create_from_cart(user=user, shipping=valid_shipping)
        other = user_factory(is_email_verified=True)
        resp = client_for(other).get(f"/api/v1/orders/{order.pk}/")
        assert resp.status_code == status.HTTP_404_NOT_FOUND


# =========================================================================== #
# POST /orders/{id}/pay/
# =========================================================================== #
class TestOrderPayEndpoint:
    def test_transitions_new_to_paid(self, client_for, filled_cart, valid_shipping) -> None:
        user, *_ = filled_cart
        order = order_create_from_cart(user=user, shipping=valid_shipping)
        resp = client_for(user).post(f"/api/v1/orders/{order.pk}/pay/")
        assert resp.status_code == status.HTTP_200_OK
        assert resp.json()["status"] == OrderStatus.PAID

    def test_paid_twice_returns_409(self, client_for, filled_cart, valid_shipping) -> None:
        user, *_ = filled_cart
        order = order_create_from_cart(user=user, shipping=valid_shipping)
        client_for(user).post(f"/api/v1/orders/{order.pk}/pay/")
        resp = client_for(user).post(f"/api/v1/orders/{order.pk}/pay/")
        assert resp.status_code == status.HTTP_409_CONFLICT


# =========================================================================== #
# POST /orders/{id}/cancel/
# =========================================================================== #
class TestOrderCancelEndpoint:
    def test_cancels_new(self, client_for, filled_cart, valid_shipping) -> None:
        user, p1, _ = filled_cart
        stock_before = p1.stock
        order = order_create_from_cart(user=user, shipping=valid_shipping)
        resp = client_for(user).post(f"/api/v1/orders/{order.pk}/cancel/")
        assert resp.status_code == status.HTTP_200_OK
        assert resp.json()["status"] == OrderStatus.CANCELLED
        p1.refresh_from_db()
        assert p1.stock == stock_before

    def test_cannot_cancel_cancelled(self, client_for, filled_cart, valid_shipping) -> None:
        user, *_ = filled_cart
        order = order_create_from_cart(user=user, shipping=valid_shipping)
        client_for(user).post(f"/api/v1/orders/{order.pk}/cancel/")
        resp = client_for(user).post(f"/api/v1/orders/{order.pk}/cancel/")
        assert resp.status_code == status.HTTP_409_CONFLICT


# =========================================================================== #
# Admin endpoints
# =========================================================================== #
class TestAdminOrderEndpoints:
    def test_list_requires_admin(self, client_for, user, filled_cart, valid_shipping) -> None:
        resp = client_for(user).get("/api/v1/admin/orders/")
        assert resp.status_code == status.HTTP_403_FORBIDDEN

    def test_list_as_admin(self, client_for, staff_user, filled_cart, valid_shipping) -> None:
        owner, *_ = filled_cart
        order_create_from_cart(user=owner, shipping=valid_shipping)
        resp = client_for(staff_user).get("/api/v1/admin/orders/")
        assert resp.status_code == status.HTTP_200_OK
        assert resp.json()["count"] == 1

    def test_admin_status_transition(
        self, client_for, staff_user, filled_cart, valid_shipping
    ) -> None:
        owner, *_ = filled_cart
        order = order_create_from_cart(user=owner, shipping=valid_shipping)
        order_pay(user=owner, order_id=order.pk)

        resp = client_for(staff_user).patch(
            f"/api/v1/admin/orders/{order.pk}/",
            {"status": OrderStatus.COMPLETED.value},
            format="json",
        )
        assert resp.status_code == status.HTTP_200_OK
        assert resp.json()["status"] == OrderStatus.COMPLETED

    def test_admin_illegal_transition(
        self, client_for, staff_user, filled_cart, valid_shipping
    ) -> None:
        owner, *_ = filled_cart
        order = order_create_from_cart(user=owner, shipping=valid_shipping)
        # NEW -> COMPLETED is not allowed
        resp = client_for(staff_user).patch(
            f"/api/v1/admin/orders/{order.pk}/",
            {"status": OrderStatus.COMPLETED.value},
            format="json",
        )
        assert resp.status_code == status.HTTP_409_CONFLICT
        assert resp.json()["error"]["code"] == "INVALID_ORDER_TRANSITION"
