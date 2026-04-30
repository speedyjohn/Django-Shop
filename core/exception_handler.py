"""Centralized DRF exception handler.

Converts any exception raised during request handling into a response
with the unified error envelope::

    {
        "error": {
            "code": "INSUFFICIENT_STOCK",
            "message": "Not enough stock for 'MacBook Pro'",
            "details": {"product_id": "...", "requested": 5, "available": 2}
        }
    }

Wire up via ``REST_FRAMEWORK['EXCEPTION_HANDLER']`` in settings.
"""

from __future__ import annotations

import logging
from typing import Any

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.http import Http404
from rest_framework import exceptions as drf_exceptions
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_default_handler

from core.exceptions import (
    ApplicationError,
    AuthenticationError,
    NotFoundError,
    PermissionDeniedError,
    ValidationError,
)

logger = logging.getLogger(__name__)


def _envelope(code: str, message: str, details: dict[str, Any] | None = None) -> dict[str, Any]:
    """Build the standard ``{"error": {...}}`` response body."""
    return {
        "error": {
            "code": code,
            "message": message,
            "details": details or {},
        }
    }


def _translate_drf_exception(exc: drf_exceptions.APIException) -> tuple[str, str, dict[str, Any]]:
    """Translate a DRF exception into ``(code, message, details)``."""
    if isinstance(exc, drf_exceptions.ValidationError):
        # DRF ValidationError.detail can be dict / list / scalar
        detail = exc.detail
        if isinstance(detail, dict):
            message = "Validation failed."
            details: dict[str, Any] = {"fields": detail}
        elif isinstance(detail, list):
            message = "; ".join(str(item) for item in detail) or "Validation failed."
            details = {}
        else:
            message = str(detail)
            details = {}
        return "VALIDATION_ERROR", message, details

    if isinstance(exc, drf_exceptions.AuthenticationFailed):
        return "AUTHENTICATION_FAILED", str(exc.detail), {}
    if isinstance(exc, drf_exceptions.NotAuthenticated):
        return "NOT_AUTHENTICATED", str(exc.detail), {}
    if isinstance(exc, drf_exceptions.PermissionDenied):
        return "PERMISSION_DENIED", str(exc.detail), {}
    if isinstance(exc, drf_exceptions.NotFound):
        return "NOT_FOUND", str(exc.detail), {}
    if isinstance(exc, drf_exceptions.MethodNotAllowed):
        return "METHOD_NOT_ALLOWED", str(exc.detail), {}
    if isinstance(exc, drf_exceptions.Throttled):
        details = {"retry_after": exc.wait} if exc.wait is not None else {}
        return "THROTTLED", str(exc.detail), details
    if isinstance(exc, drf_exceptions.ParseError):
        return "PARSE_ERROR", str(exc.detail), {}
    if isinstance(exc, drf_exceptions.UnsupportedMediaType):
        return "UNSUPPORTED_MEDIA_TYPE", str(exc.detail), {}

    return "API_ERROR", str(exc.detail), {}


def custom_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    """Return a :class:`Response` with the unified error envelope.

    Args:
        exc: The exception raised during view handling.
        context: DRF context dict (contains ``view``, ``request``, ``args``, ``kwargs``).

    Returns:
        A DRF Response with the error envelope, or ``None`` if the exception
        is unrecognized — in which case DRF will raise a 500.
    """
    # ------------------------------------------------------------------ #
    # Our own domain exceptions
    # ------------------------------------------------------------------ #
    if isinstance(exc, ApplicationError):
        return Response(
            _envelope(exc.code, exc.message, exc.details),
            status=exc.status_code,
        )

    # ------------------------------------------------------------------ #
    # Django → map to our types before DRF sees them
    # ------------------------------------------------------------------ #
    if isinstance(exc, Http404):
        err = NotFoundError("Resource not found.")
        return Response(_envelope(err.code, err.message, err.details), status=err.status_code)

    if isinstance(exc, DjangoPermissionDenied):
        err = PermissionDeniedError("Permission denied.")
        return Response(_envelope(err.code, err.message, err.details), status=err.status_code)

    # ------------------------------------------------------------------ #
    # DRF exceptions
    # ------------------------------------------------------------------ #
    response = drf_default_handler(exc, context)
    if response is not None and isinstance(exc, drf_exceptions.APIException):
        code, message, details = _translate_drf_exception(exc)
        response.data = _envelope(code, message, details)
        return response

    # ------------------------------------------------------------------ #
    # Anything else → log and let DRF return 500
    # ------------------------------------------------------------------ #
    logger.exception("Unhandled exception in %s: %s", context.get("view"), exc)
    return None


# Re-export for convenience
__all__ = (
    "ApplicationError",
    "AuthenticationError",
    "NotFoundError",
    "PermissionDeniedError",
    "ValidationError",
    "custom_exception_handler",
)
