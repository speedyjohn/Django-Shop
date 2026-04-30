"""Tests for review models."""

from __future__ import annotations

import pytest
from django.db.utils import IntegrityError

from apps.reviews.models import Review

pytestmark = pytest.mark.django_db


class TestReview:
    def test_unique_product_user(self, user, product) -> None:
        Review.objects.create(product=product, user=user, rating=5, text="")
        with pytest.raises(IntegrityError):
            Review.objects.create(product=product, user=user, rating=3, text="")

    def test_same_user_can_review_different_products(self, user, product_factory) -> None:
        p1 = product_factory()
        p2 = product_factory()
        Review.objects.create(product=p1, user=user, rating=5)
        Review.objects.create(product=p2, user=user, rating=4)
        assert Review.objects.count() == 2

    def test_different_users_can_review_same_product(self, user_factory, product) -> None:
        u1 = user_factory()
        u2 = user_factory()
        Review.objects.create(product=product, user=u1, rating=5)
        Review.objects.create(product=product, user=u2, rating=3)
        assert Review.objects.count() == 2
