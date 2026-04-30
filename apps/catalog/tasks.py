"""Celery tasks for the catalog app (bulk operations)."""

from __future__ import annotations

import base64
import io
from typing import Any

from celery import shared_task


@shared_task(name="catalog.import_products_task", bind=True)
def import_products_task(
    self,  # type: ignore[no-untyped-def]
    *,
    file_content_b64: str,
    file_extension: str,
    strict: bool,
) -> dict[str, Any]:
    """Async variant of :func:`apps.catalog.services.products_import`.

    Files are passed as base64 because Celery JSON serializers cannot
    carry raw bytes. The task decodes them and calls the sync import
    service so the two code paths behave identically.

    Args:
        file_content_b64: Base64-encoded file bytes.
        file_extension: ``"csv"``, ``"xlsx"``, or ``"xls"``.
        strict: If True, any row-level error aborts the whole import.

    Returns:
        The same dict shape ``{"created": N, "errors": [...]}`` as the
        sync service.
    """
    from apps.catalog.services import products_import

    raw = base64.b64decode(file_content_b64)
    stream = io.BytesIO(raw)
    return products_import(file_stream=stream, file_extension=file_extension, strict=strict)
