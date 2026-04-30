"""Tests for the remaining branches of core.exception_handler."""

from __future__ import annotations

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.http import Http404
from rest_framework import exceptions as drf_exceptions
from rest_framework import status

from core.exception_handler import custom_exception_handler


class TestExceptionHandlerTranslation:
    def test_django_http404(self) -> None:
        resp = custom_exception_handler(Http404("missing"), context={})
        assert resp is not None
        assert resp.status_code == status.HTTP_404_NOT_FOUND
        assert resp.data["error"]["code"] == "NOT_FOUND"

    def test_django_permission_denied(self) -> None:
        resp = custom_exception_handler(DjangoPermissionDenied(), context={})
        assert resp is not None
        assert resp.status_code == status.HTTP_403_FORBIDDEN
        assert resp.data["error"]["code"] == "PERMISSION_DENIED"

    def test_drf_permission_denied(self) -> None:
        resp = custom_exception_handler(drf_exceptions.PermissionDenied(), context={})
        assert resp is not None
        assert resp.status_code == status.HTTP_403_FORBIDDEN
        assert resp.data["error"]["code"] == "PERMISSION_DENIED"

    def test_drf_not_found(self) -> None:
        resp = custom_exception_handler(drf_exceptions.NotFound(), context={})
        assert resp is not None
        assert resp.status_code == status.HTTP_404_NOT_FOUND
        assert resp.data["error"]["code"] == "NOT_FOUND"

    def test_drf_method_not_allowed(self) -> None:
        resp = custom_exception_handler(drf_exceptions.MethodNotAllowed("POST"), context={})
        assert resp is not None
        assert resp.status_code == status.HTTP_405_METHOD_NOT_ALLOWED
        assert resp.data["error"]["code"] == "METHOD_NOT_ALLOWED"

    def test_drf_throttled(self) -> None:
        resp = custom_exception_handler(drf_exceptions.Throttled(wait=60), context={})
        assert resp is not None
        assert resp.status_code == status.HTTP_429_TOO_MANY_REQUESTS
        body = resp.data["error"]
        assert body["code"] == "THROTTLED"
        assert body["details"] == {"retry_after": 60}

    def test_drf_parse_error(self) -> None:
        resp = custom_exception_handler(drf_exceptions.ParseError(), context={})
        assert resp is not None
        assert resp.status_code == status.HTTP_400_BAD_REQUEST
        assert resp.data["error"]["code"] == "PARSE_ERROR"

    def test_drf_authentication_failed(self) -> None:
        resp = custom_exception_handler(drf_exceptions.AuthenticationFailed(), context={})
        assert resp is not None
        assert resp.status_code == status.HTTP_401_UNAUTHORIZED
        assert resp.data["error"]["code"] == "AUTHENTICATION_FAILED"

    def test_drf_validation_error_list_detail(self) -> None:
        resp = custom_exception_handler(drf_exceptions.ValidationError(["some error"]), context={})
        assert resp is not None
        assert resp.status_code == status.HTTP_400_BAD_REQUEST
        assert resp.data["error"]["code"] == "VALIDATION_ERROR"
        assert "some error" in resp.data["error"]["message"]

    def test_drf_validation_error_string_detail(self) -> None:
        # Construct with string detail
        exc = drf_exceptions.ValidationError("scalar message")
        resp = custom_exception_handler(exc, context={})
        assert resp is not None
        assert resp.status_code == status.HTTP_400_BAD_REQUEST
