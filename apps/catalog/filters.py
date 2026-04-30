"""FilterSets for the catalog app.

Used by the public product list endpoint to support query-string
filtering without leaking business logic into the view.

Attribute filtering uses the ``attributes__<key>`` JSON-field lookup.
django-filter does not expose arbitrary JSON keys automatically, so a
small custom method collects ``attributes__*`` query parameters and
applies them as a single ``filter(**{...})`` call.
"""

from __future__ import annotations

from typing import Any

import django_filters
from django.db.models import QuerySet

from apps.catalog.models import Product


class ProductFilter(django_filters.FilterSet):
    """Filters exposed on ``GET /products/``."""

    category = django_filters.CharFilter(
        field_name="category__slug",
        lookup_expr="exact",
    )
    price_min = django_filters.NumberFilter(field_name="price", lookup_expr="gte")
    price_max = django_filters.NumberFilter(field_name="price", lookup_expr="lte")
    search = django_filters.CharFilter(method="filter_search")
    in_stock = django_filters.BooleanFilter(method="filter_in_stock")

    class Meta:
        model = Product
        fields = ("category", "price_min", "price_max", "search", "in_stock")

    def filter_search(
        self,
        queryset: QuerySet[Product],
        name: str,
        value: str,
    ) -> QuerySet[Product]:
        """Case-insensitive partial match across name and description."""
        if not value:
            return queryset
        from django.db.models import Q

        return queryset.filter(
            Q(name__icontains=value) | Q(description__icontains=value),
        )

    def filter_in_stock(
        self,
        queryset: QuerySet[Product],
        name: str,
        value: bool | None,
    ) -> QuerySet[Product]:
        if value is None:
            return queryset
        return queryset.filter(stock__gt=0) if value else queryset.filter(stock=0)

    @property
    def qs(self) -> QuerySet[Product]:  # type: ignore[override]
        """Extend base qs with ``attributes__<key>=<value>`` filters."""
        queryset = super().qs
        extra: dict[str, Any] = {}
        for key, value in self.data.items():
            if key.startswith("attributes__") and value != "":
                # Map ``attributes__ram=16GB`` to ``attributes__ram="16GB"``.
                extra[key] = value
        if extra:
            queryset = queryset.filter(**extra)
        return queryset
