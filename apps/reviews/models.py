"""Domain model for the reviews app."""

from __future__ import annotations

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from core.models import BaseModel


class Review(BaseModel):
    """A single product review authored by a user.

    One review per ``(product, user)`` pair enforced at the DB level.
    """

    product = models.ForeignKey(
        "catalog.Product",
        on_delete=models.CASCADE,
        related_name="reviews",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="reviews",
    )
    rating = models.PositiveSmallIntegerField(
        validators=(MinValueValidator(1), MaxValueValidator(5)),
    )
    text = models.TextField(blank=True)

    class Meta:
        verbose_name = "Review"
        verbose_name_plural = "Reviews"
        ordering = ("-created_at",)
        constraints = [
            models.UniqueConstraint(
                fields=("product", "user"),
                name="review_unique_product_user",
            ),
        ]
        indexes = [
            models.Index(fields=("product", "-created_at")),
        ]

    def __str__(self) -> str:  # pragma: no cover - trivial
        return f"Review by {self.user_id} on {self.product_id}: {self.rating}"
