"""HTTP views for the reviews app."""

from __future__ import annotations

from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.reviews.selectors import review_get_by_id, review_list_for_product
from apps.reviews.serializers import (
    ReviewCreateInputSerializer,
    ReviewOutputSerializer,
    ReviewUpdateInputSerializer,
)
from apps.reviews.services import review_create, review_delete, review_update
from core.exceptions import NotFoundError
from core.pagination import StandardPageNumberPagination
from core.permissions import IsAdmin


class ProductReviewsView(APIView):
    """``GET /products/{product_id}/reviews/`` — list reviews for a product.

    ``POST /products/{product_id}/reviews/`` — create a review (auth + purchased).
    """

    def get_permissions(self):  # type: ignore[override]
        if self.request.method == "POST":
            return [IsAuthenticated()]
        return [AllowAny()]

    @extend_schema(tags=["reviews"], responses={200: ReviewOutputSerializer(many=True)})
    def get(self, request: Request, product_id: str) -> Response:
        queryset = review_list_for_product(product_id=product_id)
        paginator = StandardPageNumberPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        serializer = ReviewOutputSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    @extend_schema(
        tags=["reviews"],
        request=ReviewCreateInputSerializer,
        responses={201: ReviewOutputSerializer},
    )
    def post(self, request: Request, product_id: str) -> Response:
        serializer = ReviewCreateInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        review = review_create(
            user=request.user,
            product_id=product_id,
            rating=serializer.validated_data["rating"],
            text=serializer.validated_data.get("text", ""),
        )
        return Response(
            ReviewOutputSerializer(review).data,
            status=status.HTTP_201_CREATED,
        )


class ReviewDetailView(APIView):
    """``PATCH /reviews/{id}/`` — owner-only update.

    ``DELETE /reviews/{id}/`` — owner-only delete.
    """

    permission_classes = (IsAuthenticated,)

    def _get(self, pk: str):
        review = review_get_by_id(review_id=pk)
        if review is None:
            raise NotFoundError(
                "Review not found.",
                code="REVIEW_NOT_FOUND",
                details={"review_id": str(pk)},
            )
        return review

    @extend_schema(
        tags=["reviews"],
        request=ReviewUpdateInputSerializer,
        responses={200: ReviewOutputSerializer},
    )
    def patch(self, request: Request, pk: str) -> Response:
        serializer = ReviewUpdateInputSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        review = review_update(
            review=self._get(pk),
            user=request.user,
            data=dict(serializer.validated_data),
        )
        return Response(ReviewOutputSerializer(review).data)

    @extend_schema(
        tags=["reviews"],
        responses={204: OpenApiResponse(description="Review deleted.")},
    )
    def delete(self, request: Request, pk: str) -> Response:
        review_delete(review=self._get(pk), user=request.user, is_admin=False)
        return Response(status=status.HTTP_204_NO_CONTENT)


class AdminReviewDetailView(APIView):
    """``DELETE /admin/reviews/{id}/`` — admin can delete any review."""

    permission_classes = (IsAdmin,)

    def _get(self, pk: str):
        review = review_get_by_id(review_id=pk)
        if review is None:
            raise NotFoundError(
                "Review not found.",
                code="REVIEW_NOT_FOUND",
                details={"review_id": str(pk)},
            )
        return review

    @extend_schema(
        tags=["reviews-admin"],
        responses={204: OpenApiResponse(description="Review deleted by admin.")},
    )
    def delete(self, request: Request, pk: str) -> Response:
        review_delete(review=self._get(pk), user=request.user, is_admin=True)
        return Response(status=status.HTTP_204_NO_CONTENT)
