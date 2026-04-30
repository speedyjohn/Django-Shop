"""URL configuration for the catalog app."""

from __future__ import annotations

from django.urls import include, path

from apps.catalog.views import (
    AdminCategoryCreateView,
    AdminCategoryDetailView,
    AdminProductDetailView,
    AdminProductImportView,
    AdminProductListCreateView,
    CategoryDetailView,
    CategoryListView,
    ProductDetailView,
    ProductListView,
)

# Public
categories_urlpatterns = [
    path("", CategoryListView.as_view(), name="category-list"),
    path("<slug:slug>/", CategoryDetailView.as_view(), name="category-detail"),
]

products_urlpatterns = [
    path("", ProductListView.as_view(), name="product-list"),
    path("<slug:slug>/", ProductDetailView.as_view(), name="product-detail"),
]

# Admin
admin_categories_urlpatterns = [
    path("", AdminCategoryCreateView.as_view(), name="admin-category-create"),
    path("<uuid:pk>/", AdminCategoryDetailView.as_view(), name="admin-category-detail"),
]

admin_products_urlpatterns = [
    path("", AdminProductListCreateView.as_view(), name="admin-product-list-create"),
    path("import/", AdminProductImportView.as_view(), name="admin-product-import"),
    path("<uuid:pk>/", AdminProductDetailView.as_view(), name="admin-product-detail"),
]

urlpatterns = [
    path("categories/", include(categories_urlpatterns)),
    path("products/", include(products_urlpatterns)),
    path("admin/categories/", include(admin_categories_urlpatterns)),
    path("admin/products/", include(admin_products_urlpatterns)),
]
