"""Pagination classes used across the API."""

from __future__ import annotations

from rest_framework.pagination import PageNumberPagination


class StandardPageNumberPagination(PageNumberPagination):
    """Default page-number pagination.

    Query parameters:
        - ``page``: page number, 1-indexed.
        - ``page_size``: page size (default 20, max 100).

    Response shape::

        {
            "count": 150,
            "next": "http://.../?page=3",
            "previous": "http://.../?page=1",
            "results": [...]
        }
    """

    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100
