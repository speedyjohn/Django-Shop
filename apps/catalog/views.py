"""HTTP views for the catalog app.

Public endpoints:
    - GET  /categories/
    - GET  /categories/{slug}/
    - GET  /products/            (filters, search, ordering, pagination)
    - GET  /products/{slug}/

Admin endpoints (staff only):
    - POST   /admin/categories/
    - PATCH  /admin/categories/{id}/
    - DELETE /admin/categories/{id}/
    - POST   /admin/products/
    - PATCH  /admin/products/{id}/
    - DELETE /admin/products/{id}/
"""

from __future__ import annotations

from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import extend_schema
from rest_framework import filters, generics, status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.filters import ProductFilter
from apps.catalog.models import Category, Product
from apps.catalog.selectors import (
    category_get_by_slug,
    category_list_active,
    product_get_by_slug,
    product_list_admin,
    product_list_public,
)
from apps.catalog.serializers import (
    CategoryCreateInputSerializer,
    CategoryOutputSerializer,
    CategoryUpdateInputSerializer,
    ProductCreateInputSerializer,
    ProductDetailOutputSerializer,
    ProductImportAsyncResultSerializer,
    ProductImportInputSerializer,
    ProductImportResultSerializer,
    ProductListOutputSerializer,
    ProductUpdateInputSerializer,
)
from apps.catalog.services import (
    category_create,
    category_delete,
    category_update,
    product_create,
    product_delete,
    product_update,
    products_import,
)
from core.exceptions import NotFoundError
from core.permissions import IsAdmin


# =========================================================================== #
# Public — categories
# =========================================================================== #
class CategoryListView(generics.ListAPIView):
    """``GET /categories/`` — list active categories."""

    permission_classes = (AllowAny,)
    serializer_class = CategoryOutputSerializer
    pagination_class = None  # categories are few — return them all

    def get_queryset(self):  # type: ignore[override]
        return category_list_active()

    @extend_schema(tags=["catalog"])
    def get(self, request: Request, *args, **kwargs) -> Response:  # type: ignore[override]
        return super().get(request, *args, **kwargs)


class CategoryDetailView(APIView):
    """``GET /categories/{slug}/``."""

    permission_classes = (AllowAny,)

    @extend_schema(tags=["catalog"], responses={200: CategoryOutputSerializer})
    def get(self, request: Request, slug: str) -> Response:
        category = category_get_by_slug(slug=slug)
        if category is None:
            raise NotFoundError(
                "Category not found.",
                code="CATEGORY_NOT_FOUND",
                details={"slug": slug},
            )
        return Response(CategoryOutputSerializer(category).data)


# =========================================================================== #
# Public — products
# =========================================================================== #
class ProductListView(generics.ListAPIView):
    """``GET /products/`` — filterable, searchable, orderable."""

    permission_classes = (AllowAny,)
    serializer_class = ProductListOutputSerializer
    filterset_class = ProductFilter
    filter_backends = (
        DjangoFilterBackend,
        filters.OrderingFilter,
    )
    ordering_fields = ("price", "created_at", "name")
    ordering = ("-created_at",)

    def get_queryset(self):  # type: ignore[override]
        return product_list_public()

    @extend_schema(tags=["catalog"])
    def get(self, request: Request, *args, **kwargs) -> Response:  # type: ignore[override]
        return super().get(request, *args, **kwargs)


class ProductDetailView(APIView):
    """``GET /products/{slug}/``."""

    permission_classes = (AllowAny,)

    @extend_schema(tags=["catalog"], responses={200: ProductDetailOutputSerializer})
    def get(self, request: Request, slug: str) -> Response:
        product = product_get_by_slug(slug=slug)
        if product is None:
            raise NotFoundError(
                "Product not found.",
                code="PRODUCT_NOT_FOUND",
                details={"slug": slug},
            )
        return Response(ProductDetailOutputSerializer(product).data)


# =========================================================================== #
# Admin — categories
# =========================================================================== #
class AdminCategoryCreateView(APIView):
    permission_classes = (IsAdmin,)

    @extend_schema(
        tags=["catalog-admin"],
        request=CategoryCreateInputSerializer,
        responses={201: CategoryOutputSerializer},
    )
    def post(self, request: Request) -> Response:
        serializer = CategoryCreateInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        category = category_create(**serializer.validated_data)
        return Response(
            CategoryOutputSerializer(category).data,
            status=status.HTTP_201_CREATED,
        )


class AdminCategoryDetailView(APIView):
    permission_classes = (IsAdmin,)

    def _get(self, pk: str) -> Category:
        category = Category.objects.filter(pk=pk).first()
        if category is None:
            raise NotFoundError(
                "Category not found.",
                code="CATEGORY_NOT_FOUND",
                details={"id": str(pk)},
            )
        return category

    @extend_schema(
        tags=["catalog-admin"],
        request=CategoryUpdateInputSerializer,
        responses={200: CategoryOutputSerializer},
    )
    def patch(self, request: Request, pk: str) -> Response:
        serializer = CategoryUpdateInputSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        category = category_update(category=self._get(pk), data=serializer.validated_data)
        return Response(CategoryOutputSerializer(category).data)

    @extend_schema(tags=["catalog-admin"], responses={204: None})
    def delete(self, request: Request, pk: str) -> Response:
        category_delete(category=self._get(pk))
        return Response(status=status.HTTP_204_NO_CONTENT)


# =========================================================================== #
# Admin — products
# =========================================================================== #
class AdminProductListCreateView(APIView):
    permission_classes = (IsAdmin,)

    @extend_schema(tags=["catalog-admin"], responses={200: ProductListOutputSerializer(many=True)})
    def get(self, request: Request) -> Response:
        # Admin listing does not use pagination filter set here — kept simple.
        qs = product_list_admin()
        return Response(ProductListOutputSerializer(qs, many=True).data)

    @extend_schema(
        tags=["catalog-admin"],
        request=ProductCreateInputSerializer,
        responses={201: ProductDetailOutputSerializer},
    )
    def post(self, request: Request) -> Response:
        serializer = ProductCreateInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        product = product_create(**serializer.validated_data)
        return Response(
            ProductDetailOutputSerializer(product).data,
            status=status.HTTP_201_CREATED,
        )


class AdminProductDetailView(APIView):
    permission_classes = (IsAdmin,)

    def _get(self, pk: str) -> Product:
        product = Product.objects.select_related("category").filter(pk=pk).first()
        if product is None:
            raise NotFoundError(
                "Product not found.",
                code="PRODUCT_NOT_FOUND",
                details={"id": str(pk)},
            )
        return product

    @extend_schema(tags=["catalog-admin"], responses={200: ProductDetailOutputSerializer})
    def get(self, request: Request, pk: str) -> Response:
        return Response(ProductDetailOutputSerializer(self._get(pk)).data)

    @extend_schema(
        tags=["catalog-admin"],
        request=ProductUpdateInputSerializer,
        responses={200: ProductDetailOutputSerializer},
    )
    def patch(self, request: Request, pk: str) -> Response:
        serializer = ProductUpdateInputSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        product = product_update(product=self._get(pk), data=serializer.validated_data)
        return Response(ProductDetailOutputSerializer(product).data)

    @extend_schema(tags=["catalog-admin"], responses={204: None})
    def delete(self, request: Request, pk: str) -> Response:
        product_delete(product=self._get(pk))
        return Response(status=status.HTTP_204_NO_CONTENT)


# =========================================================================== #
# Admin — bulk import
# =========================================================================== #
class AdminProductImportView(APIView):
    """``POST /admin/products/import/`` — import products from CSV/Excel.

    Multipart form fields:
        - ``file``: the .csv, .xlsx, or .xls to import.
        - ``strict``: if "true", any row error aborts the entire import.
        - ``async_import``: if "true", process via Celery and return a task id.
    """

    permission_classes = (IsAdmin,)
    parser_classes = (MultiPartParser, FormParser)

    @extend_schema(
        tags=["catalog-admin"],
        request=ProductImportInputSerializer,
        responses={
            200: ProductImportResultSerializer,
            202: ProductImportAsyncResultSerializer,
        },
    )
    def post(self, request: Request) -> Response:
        serializer = ProductImportInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        upload = serializer.validated_data["file"]
        strict = bool(serializer.validated_data.get("strict", False))
        async_import = bool(serializer.validated_data.get("async_import", False))

        ext = upload.name.rsplit(".", 1)[-1] if "." in upload.name else ""

        if async_import:
            import base64

            from apps.catalog.tasks import import_products_task

            file_bytes = upload.read()
            task = import_products_task.delay(
                file_content_b64=base64.b64encode(file_bytes).decode("ascii"),
                file_extension=ext,
                strict=strict,
            )
            return Response(
                {"task_id": task.id, "status": "queued"},
                status=status.HTTP_202_ACCEPTED,
            )

        result = products_import(file_stream=upload, file_extension=ext, strict=strict)
        return Response(result)
