"""Tests for review selectors."""

from __future__ import annotations

import pytest

from apps.reviews.models import Review
from apps.reviews.selectors import (
    review_exists_for_user_and_product,
    review_get_by_id,
    review_list_for_product,
)

pytestmark = pytest.mark.django_db


class TestReviewSelectors:
    def test_list_for_product(self, user_factory, product) -> None:
        u1 = user_factory()
        u2 = user_factory()
        Review.objects.create(product=product, user=u1, rating=5)
        Review.objects.create(product=product, user=u2, rating=3)
        qs = review_list_for_product(product_id=product.pk)
        assert qs.count() == 2

    def test_list_ordered_newest_first(self, user_factory, product) -> None:
        u1 = user_factory()
        u2 = user_factory()
        first = Review.objects.create(product=product, user=u1, rating=5)
        second = Review.objects.create(product=product, user=u2, rating=3)
        qs = list(review_list_for_product(product_id=product.pk))
        assert qs[0].pk == second.pk
        assert qs[1].pk == first.pk

    def test_get_by_id(self, user, product) -> None:
        review = Review.objects.create(product=product, user=user, rating=5)
        assert review_get_by_id(review_id=review.pk) == review

    def test_get_by_id_missing(self) -> None:
        assert review_get_by_id(review_id="00000000-0000-0000-0000-000000000000") is None

    def test_exists_for_user_and_product(self, user, product) -> None:
        assert review_exists_for_user_and_product(user_id=user.pk, product_id=product.pk) is False
        Review.objects.create(product=product, user=user, rating=5)
        assert review_exists_for_user_and_product(user_id=user.pk, product_id=product.pk) is True
