"""Custom application-level exceptions.

These exceptions carry a machine-readable ``code`` plus a human-readable
``message`` and optional ``details`` dict. They are translated into HTTP
responses by :mod:`core.exception_handler`.

Code constants use ``UPPER_SNAKE_CASE`` so the Angular client can branch
on them without parsing text.
"""

from __future__ import annotations

from typing import Any


class ApplicationError(Exception):
    """Base class for all application-level errors.

    Attributes:
        code: Machine-readable error code (e.g. ``"INSUFFICIENT_STOCK"``).
        message: Human-readable description of the error.
        details: Optional structured context for the client.
        status_code: HTTP status code used by the exception handler.
    """

    code: str = "APPLICATION_ERROR"
    status_code: int = 400

    def __init__(
        self,
        message: str | None = None,
        *,
        code: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.message = message or self.__class__.__name__
        if code is not None:
            self.code = code
        self.details = details or {}
        super().__init__(self.message)

    def to_dict(self) -> dict[str, Any]:
        """Serialize exception as the standard error payload."""
        return {
            "code": self.code,
            "message": self.message,
            "details": self.details,
        }


class ValidationError(ApplicationError):
    """400 — business-rule validation failed."""

    code = "VALIDATION_ERROR"
    status_code = 400


class AuthenticationError(ApplicationError):
    """401 — missing, invalid, or expired credentials."""

    code = "AUTHENTICATION_ERROR"
    status_code = 401


class PermissionDeniedError(ApplicationError):
    """403 — authenticated but lacks permission for this action."""

    code = "PERMISSION_DENIED"
    status_code = 403


class NotFoundError(ApplicationError):
    """404 — target resource does not exist."""

    code = "NOT_FOUND"
    status_code = 404


class ConflictError(ApplicationError):
    """409 — conflict with current resource state.

    Examples include attempting to cancel a completed order or
    creating a duplicate review.
    """

    code = "CONFLICT"
    status_code = 409


class InsufficientStockError(ValidationError):
    """400 — requested quantity exceeds available stock.

    Details typically include ``product_id``, ``requested``, ``available``.
    """

    code = "INSUFFICIENT_STOCK"
    status_code = 400
