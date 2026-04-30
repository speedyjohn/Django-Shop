"""API-level tests for reviews endpoints."""

from __future__ import annotations

import pytest
from rest_framework import status
from rest_framework.test import APIClient

from apps.reviews.models import Review
from apps.reviews.services import review_create

pytestmark = pytest.mark.django_db


# =========================================================================== #
# GET /products/{id}/reviews/
# =========================================================================== #
class TestProductReviewsList:
    def test_anonymous_can_list(self, api_client: APIClient, user_factory, product) -> None:
        u1 = user_factory()
        Review.objects.create(product=product, user=u1, rating=5)
        resp = api_client.get(f"/api/v1/products/{product.pk}/reviews/")
        assert resp.status_code == status.HTTP_200_OK
        assert resp.json()["count"] == 1

    def test_list_empty(self, api_client: APIClient, product) -> None:
        resp = api_client.get(f"/api/v1/products/{product.pk}/reviews/")
        assert resp.status_code == status.HTTP_200_OK
        assert resp.json()["count"] == 0


# =========================================================================== #
# POST /products/{id}/reviews/
# =========================================================================== #
class TestProductReviewsCreate:
    def test_happy_path(self, client_for, verified_user, product, completed_purchase) -> None:
        completed_purchase(user=verified_user, product=product)
        resp = client_for(verified_user).post(
            f"/api/v1/products/{product.pk}/reviews/",
            {"rating": 5, "text": "Great!"},
            format="json",
        )
        assert resp.status_code == status.HTTP_201_CREATED
        assert resp.json()["rating"] == 5

    def test_requires_auth(self, api_client: APIClient, product) -> None:
        resp = api_client.post(
            f"/api/v1/products/{product.pk}/reviews/",
            {"rating": 5},
            format="json",
        )
        assert resp.status_code == status.HTTP_401_UNAUTHORIZED

    def test_rejects_without_purchase(self, client_for, verified_user, product) -> None:
        resp = client_for(verified_user).post(
            f"/api/v1/products/{product.pk}/reviews/",
            {"rating": 5},
            format="json",
        )
        assert resp.status_code == status.HTTP_403_FORBIDDEN
        assert resp.json()["error"]["code"] == "PURCHASE_REQUIRED"

    def test_rejects_duplicate(
        self, client_for, verified_user, product, completed_purchase
    ) -> None:
        completed_purchase(user=verified_user, product=product)
        url = f"/api/v1/products/{product.pk}/reviews/"
        client = client_for(verified_user)
        client.post(url, {"rating": 5}, format="json")
        resp = client.post(url, {"rating": 4}, format="json")
        assert resp.status_code == status.HTTP_409_CONFLICT
        assert resp.json()["error"]["code"] == "REVIEW_ALREADY_EXISTS"

    def test_rejects_invalid_rating(
        self, client_for, verified_user, product, completed_purchase
    ) -> None:
        completed_purchase(user=verified_user, product=product)
        resp = client_for(verified_user).post(
            f"/api/v1/products/{product.pk}/reviews/",
            {"rating": 7},
            format="json",
        )
        assert resp.status_code == status.HTTP_400_BAD_REQUEST


# =========================================================================== #
# PATCH /reviews/{id}/
# =========================================================================== #
class TestReviewUpdate:
    def test_owner_updates(self, client_for, verified_user, product, completed_purchase) -> None:
        completed_purchase(user=verified_user, product=product)
        review = review_create(user=verified_user, product_id=product.pk, rating=3)
        resp = client_for(verified_user).patch(
            f"/api/v1/reviews/{review.pk}/",
            {"rating": 5, "text": "Updated"},
            format="json",
        )
        assert resp.status_code == status.HTTP_200_OK
        body = resp.json()
        assert body["rating"] == 5
        assert body["text"] == "Updated"

    def test_non_owner_rejected(
        self,
        client_for,
        verified_user,
        user_factory,
        product,
        completed_purchase,
    ) -> None:
        completed_purchase(user=verified_user, product=product)
        review = review_create(user=verified_user, product_id=product.pk, rating=3)
        other = user_factory()
        resp = client_for(other).patch(
            f"/api/v1/reviews/{review.pk}/",
            {"rating": 1},
            format="json",
        )
        assert resp.status_code == status.HTTP_403_FORBIDDEN


# =========================================================================== #
# DELETE /reviews/{id}/
# =========================================================================== #
class TestReviewDelete:
    def test_owner_deletes(self, client_for, verified_user, product, completed_purchase) -> None:
        completed_purchase(user=verified_user, product=product)
        review = review_create(user=verified_user, product_id=product.pk, rating=3)
        resp = client_for(verified_user).delete(f"/api/v1/reviews/{review.pk}/")
        assert resp.status_code == status.HTTP_204_NO_CONTENT
        assert not Review.objects.filter(pk=review.pk).exists()

    def test_missing_returns_404(self, client_for, verified_user) -> None:
        resp = client_for(verified_user).delete(
            "/api/v1/reviews/00000000-0000-0000-0000-000000000000/"
        )
        assert resp.status_code == status.HTTP_404_NOT_FOUND


# =========================================================================== #
# DELETE /admin/reviews/{id}/
# =========================================================================== #
class TestAdminReviewDelete:
    def test_admin_can_delete_any(
        self,
        client_for,
        staff_user,
        verified_user,
        product,
        completed_purchase,
    ) -> None:
        completed_purchase(user=verified_user, product=product)
        review = review_create(user=verified_user, product_id=product.pk, rating=3)
        resp = client_for(staff_user).delete(f"/api/v1/admin/reviews/{review.pk}/")
        assert resp.status_code == status.HTTP_204_NO_CONTENT
        assert not Review.objects.filter(pk=review.pk).exists()

    def test_non_admin_rejected(
        self, client_for, user, verified_user, product, completed_purchase
    ) -> None:
        completed_purchase(user=verified_user, product=product)
        review = review_create(user=verified_user, product_id=product.pk, rating=3)
        resp = client_for(user).delete(f"/api/v1/admin/reviews/{review.pk}/")
        assert resp.status_code == status.HTTP_403_FORBIDDEN
