"""Read queries for the reviews domain."""

from __future__ import annotations

import uuid

from django.db.models import QuerySet

from apps.reviews.models import Review


def review_list_for_product(*, product_id: uuid.UUID | str) -> QuerySet[Review]:
    """Return all reviews for a product, newest first."""
    return (
        Review.objects.filter(product_id=product_id)
        .select_related("user", "product")
        .order_by("-created_at")
    )


def review_get_by_id(*, review_id: uuid.UUID | str) -> Review | None:
    return Review.objects.select_related("user", "product").filter(pk=review_id).first()


def review_exists_for_user_and_product(
    *,
    user_id: uuid.UUID | str,
    product_id: uuid.UUID | str,
) -> bool:
    return Review.objects.filter(user_id=user_id, product_id=product_id).exists()
