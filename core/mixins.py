"""Reusable mixins for views and serializers."""

from __future__ import annotations

from typing import Any

from rest_framework.request import Request
from rest_framework.serializers import Serializer


class ApiErrorsMixin:
    """View mixin that ensures ``custom_exception_handler`` is in effect.

    Kept as a marker/no-op — the actual translation is done by
    :func:`core.exception_handler.custom_exception_handler`, wired globally
    via ``REST_FRAMEWORK['EXCEPTION_HANDLER']``. Add this mixin to views
    whose behaviour depends on that handler to make the intent explicit.
    """


class SerializerContextMixin:
    """Pass the request to the serializer context explicitly.

    DRF already does this for generic views, but service-style views that
    instantiate serializers directly can inherit from this mixin to keep
    context handling uniform.
    """

    def get_serializer_context(self: Any) -> dict[str, Any]:
        return {"request": getattr(self, "request", None), "view": self}


def validate_serializer(serializer_class: type[Serializer], request: Request) -> dict[str, Any]:
    """Instantiate, validate and return ``validated_data`` for a serializer.

    Args:
        serializer_class: DRF serializer class to use as a DTO.
        request: Current DRF request.

    Returns:
        The ``validated_data`` dict.

    Raises:
        rest_framework.exceptions.ValidationError: on invalid input.
    """
    serializer = serializer_class(data=request.data)
    serializer.is_valid(raise_exception=True)
    return dict(serializer.validated_data)
