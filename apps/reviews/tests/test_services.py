"""Tests for review services."""

from __future__ import annotations

import pytest

from apps.reviews.models import Review
from apps.reviews.services import review_create, review_delete, review_update
from core.exceptions import (
    ConflictError,
    NotFoundError,
    PermissionDeniedError,
    ValidationError,
)

pytestmark = pytest.mark.django_db


# =========================================================================== #
# review_create
# =========================================================================== #
class TestReviewCreate:
    def test_happy_path(self, verified_user, product, completed_purchase) -> None:
        completed_purchase(user=verified_user, product=product)
        review = review_create(
            user=verified_user,
            product_id=product.pk,
            rating=5,
            text="Great!",
        )
        assert review.pk is not None
        assert review.rating == 5

    def test_rejects_user_without_purchase(self, verified_user, product) -> None:
        with pytest.raises(PermissionDeniedError) as exc:
            review_create(user=verified_user, product_id=product.pk, rating=4)
        assert exc.value.code == "PURCHASE_REQUIRED"

    def test_rejects_user_with_non_completed_order(self, verified_user, product) -> None:
        from apps.cart.services import cart_add_item
        from apps.orders.services import order_create_from_cart
        from apps.orders.tests.conftest import VALID_SHIPPING

        cart_add_item(user=verified_user, product_id=product.pk, quantity=1)
        order_create_from_cart(user=verified_user, shipping=dict(VALID_SHIPPING))
        # Order is NEW, not COMPLETED
        with pytest.raises(PermissionDeniedError) as exc:
            review_create(user=verified_user, product_id=product.pk, rating=4)
        assert exc.value.code == "PURCHASE_REQUIRED"

    def test_rejects_duplicate_review(self, verified_user, product, completed_purchase) -> None:
        completed_purchase(user=verified_user, product=product)
        review_create(user=verified_user, product_id=product.pk, rating=5)
        with pytest.raises(ConflictError) as exc:
            review_create(user=verified_user, product_id=product.pk, rating=3)
        assert exc.value.code == "REVIEW_ALREADY_EXISTS"

    def test_rejects_invalid_rating_low(self, verified_user, product, completed_purchase) -> None:
        completed_purchase(user=verified_user, product=product)
        with pytest.raises(ValidationError) as exc:
            review_create(user=verified_user, product_id=product.pk, rating=0)
        assert exc.value.code == "INVALID_RATING"

    def test_rejects_invalid_rating_high(self, verified_user, product, completed_purchase) -> None:
        completed_purchase(user=verified_user, product=product)
        with pytest.raises(ValidationError):
            review_create(user=verified_user, product_id=product.pk, rating=6)

    def test_rejects_missing_product(self, verified_user) -> None:
        with pytest.raises(NotFoundError) as exc:
            review_create(
                user=verified_user,
                product_id="00000000-0000-0000-0000-000000000000",
                rating=5,
            )
        assert exc.value.code == "PRODUCT_NOT_FOUND"

    def test_rejects_inactive_product(
        self, verified_user, product_factory, completed_purchase
    ) -> None:
        p = product_factory(stock=10)
        completed_purchase(user=verified_user, product=p)
        p.is_active = False
        p.save(update_fields=("is_active",))
        with pytest.raises(NotFoundError):
            review_create(user=verified_user, product_id=p.pk, rating=5)


# =========================================================================== #
# review_update
# =========================================================================== #
class TestReviewUpdate:
    def test_owner_can_update(self, verified_user, product, completed_purchase) -> None:
        completed_purchase(user=verified_user, product=product)
        review = review_create(user=verified_user, product_id=product.pk, rating=3)
        updated = review_update(
            review=review,
            user=verified_user,
            data={"rating": 5, "text": "Changed my mind"},
        )
        assert updated.rating == 5
        assert updated.text == "Changed my mind"

    def test_non_owner_rejected(
        self, verified_user, user_factory, product, completed_purchase
    ) -> None:
        completed_purchase(user=verified_user, product=product)
        review = review_create(user=verified_user, product_id=product.pk, rating=3)
        other = user_factory()
        with pytest.raises(PermissionDeniedError) as exc:
            review_update(review=review, user=other, data={"rating": 1})
        assert exc.value.code == "NOT_REVIEW_OWNER"

    def test_rejects_invalid_rating(self, verified_user, product, completed_purchase) -> None:
        completed_purchase(user=verified_user, product=product)
        review = review_create(user=verified_user, product_id=product.pk, rating=3)
        with pytest.raises(ValidationError):
            review_update(review=review, user=verified_user, data={"rating": 9})


# =========================================================================== #
# review_delete
# =========================================================================== #
class TestReviewDelete:
    def test_owner_can_delete(self, verified_user, product, completed_purchase) -> None:
        completed_purchase(user=verified_user, product=product)
        review = review_create(user=verified_user, product_id=product.pk, rating=3)
        review_delete(review=review, user=verified_user, is_admin=False)
        assert not Review.objects.filter(pk=review.pk).exists()

    def test_non_owner_rejected(
        self, verified_user, user_factory, product, completed_purchase
    ) -> None:
        completed_purchase(user=verified_user, product=product)
        review = review_create(user=verified_user, product_id=product.pk, rating=3)
        other = user_factory()
        with pytest.raises(PermissionDeniedError):
            review_delete(review=review, user=other, is_admin=False)

    def test_admin_can_delete_any(
        self, verified_user, user_factory, product, completed_purchase
    ) -> None:
        completed_purchase(user=verified_user, product=product)
        review = review_create(user=verified_user, product_id=product.pk, rating=3)
        admin = user_factory(is_staff=True, is_email_verified=True)
        review_delete(review=review, user=admin, is_admin=True)
        assert not Review.objects.filter(pk=review.pk).exists()
