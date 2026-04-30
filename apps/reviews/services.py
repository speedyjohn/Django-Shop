"""Business logic for the reviews app.

Review creation is gated on three conditions:

1. The user is authenticated (handled at the view / permission layer).
2. The user has at least one ``COMPLETED`` order containing the product
   (``user_has_purchased_product`` in :mod:`apps.orders.selectors`).
3. The user does not already have a review for this product.
"""

from __future__ import annotations

import uuid
from typing import Any

from django.contrib.auth import get_user_model
from django.db import transaction

from apps.catalog.models import Product
from apps.orders.selectors import user_has_purchased_product
from apps.reviews.models import Review
from apps.reviews.selectors import review_exists_for_user_and_product
from core.exceptions import (
    ConflictError,
    NotFoundError,
    PermissionDeniedError,
    ValidationError,
)

User = get_user_model()


# --------------------------------------------------------------------------- #
# Create
# --------------------------------------------------------------------------- #
@transaction.atomic
def review_create(
    *,
    user: User,  # type: ignore[valid-type]
    product_id: uuid.UUID | str,
    rating: int,
    text: str = "",
) -> Review:
    """Create a product review.

    Raises:
        NotFoundError: Product does not exist or is inactive.
        ValidationError: Rating outside 1..5.
        PermissionDeniedError: User has not purchased this product.
        ConflictError: User already reviewed this product.
    """
    if not (1 <= rating <= 5):
        raise ValidationError(
            "Rating must be between 1 and 5.",
            code="INVALID_RATING",
            details={"rating": rating},
        )

    product = Product.objects.filter(
        pk=product_id,
        is_active=True,
        category__is_active=True,
    ).first()
    if product is None:
        raise NotFoundError(
            "Product not found.",
            code="PRODUCT_NOT_FOUND",
            details={"product_id": str(product_id)},
        )

    if not user_has_purchased_product(user=user, product_id=product.pk):
        raise PermissionDeniedError(
            "You can only review products you have purchased.",
            code="PURCHASE_REQUIRED",
            details={"product_id": str(product.pk)},
        )

    if review_exists_for_user_and_product(user_id=user.pk, product_id=product.pk):
        raise ConflictError(
            "You have already reviewed this product.",
            code="REVIEW_ALREADY_EXISTS",
            details={"product_id": str(product.pk)},
        )

    return Review.objects.create(
        product=product,
        user=user,
        rating=rating,
        text=text,
    )


# --------------------------------------------------------------------------- #
# Update / delete
# --------------------------------------------------------------------------- #
ALLOWED_REVIEW_UPDATE_FIELDS = frozenset({"rating", "text"})


@transaction.atomic
def review_update(
    *,
    review: Review,
    user: User,  # type: ignore[valid-type]
    data: dict[str, Any],
) -> Review:
    """Update the caller's own review.

    Raises:
        PermissionDeniedError: The review belongs to another user.
        ValidationError: Rating outside 1..5.
    """
    if review.user_id != user.pk:
        raise PermissionDeniedError(
            "You can only edit your own reviews.",
            code="NOT_REVIEW_OWNER",
        )

    if "rating" in data and not (1 <= data["rating"] <= 5):
        raise ValidationError(
            "Rating must be between 1 and 5.",
            code="INVALID_RATING",
            details={"rating": data["rating"]},
        )

    updated = []
    for field in ALLOWED_REVIEW_UPDATE_FIELDS & data.keys():
        setattr(review, field, data[field])
        updated.append(field)

    if updated:
        updated.append("updated_at")
        review.save(update_fields=updated)
    return review


@transaction.atomic
def review_delete(
    *,
    review: Review,
    user: User,  # type: ignore[valid-type]
    is_admin: bool = False,
) -> None:
    """Delete a review.

    Admins (``is_admin=True``) can delete any review; regular users can
    only delete their own.

    Raises:
        PermissionDeniedError: Non-admin trying to delete someone else's review.
    """
    if not is_admin and review.user_id != user.pk:
        raise PermissionDeniedError(
            "You can only delete your own reviews.",
            code="NOT_REVIEW_OWNER",
        )
    review.delete()
