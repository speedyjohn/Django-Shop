"""URL configuration for the reviews app."""

from __future__ import annotations

from django.urls import path

from apps.reviews.views import (
    AdminReviewDetailView,
    ProductReviewsView,
    ReviewDetailView,
)

urlpatterns = [
    path(
        "products/<uuid:product_id>/reviews/",
        ProductReviewsView.as_view(),
        name="product-reviews",
    ),
    path("reviews/<uuid:pk>/", ReviewDetailView.as_view(), name="review-detail"),
    path(
        "admin/reviews/<uuid:pk>/",
        AdminReviewDetailView.as_view(),
        name="admin-review-detail",
    ),
]
