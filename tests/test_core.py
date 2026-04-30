"""Tests for the centralized exception handler and custom exceptions."""

from __future__ import annotations

import pytest
from rest_framework import status
from rest_framework.exceptions import NotAuthenticated
from rest_framework.exceptions import ValidationError as DrfValidationError

from core.exception_handler import custom_exception_handler
from core.exceptions import (
    ApplicationError,
    ConflictError,
    InsufficientStockError,
    NotFoundError,
    ValidationError,
)


class TestCustomExceptions:
    def test_application_error_defaults(self) -> None:
        err = ApplicationError()
        assert err.code == "APPLICATION_ERROR"
        assert err.status_code == 400
        assert err.to_dict() == {
            "code": "APPLICATION_ERROR",
            "message": "ApplicationError",
            "details": {},
        }

    def test_insufficient_stock_carries_details(self) -> None:
        err = InsufficientStockError(
            "Not enough stock",
            details={"requested": 5, "available": 2},
        )
        payload = err.to_dict()
        assert payload["code"] == "INSUFFICIENT_STOCK"
        assert payload["details"] == {"requested": 5, "available": 2}

    def test_conflict_error_status(self) -> None:
        assert ConflictError().status_code == 409

    def test_not_found_error_status(self) -> None:
        assert NotFoundError().status_code == 404


class TestExceptionHandler:
    def test_handles_application_error(self) -> None:
        exc = ValidationError("bad input", details={"field": "name"})
        response = custom_exception_handler(exc, context={})
        assert response is not None
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data == {
            "error": {
                "code": "VALIDATION_ERROR",
                "message": "bad input",
                "details": {"field": "name"},
            }
        }

    def test_handles_drf_not_authenticated(self) -> None:
        response = custom_exception_handler(NotAuthenticated(), context={})
        assert response is not None
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert response.data["error"]["code"] == "NOT_AUTHENTICATED"

    def test_handles_drf_validation_error_with_dict(self) -> None:
        exc = DrfValidationError({"email": ["This field is required."]})
        response = custom_exception_handler(exc, context={})
        assert response is not None
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["error"]["code"] == "VALIDATION_ERROR"
        assert "fields" in response.data["error"]["details"]

    def test_returns_none_for_unknown_exception(self) -> None:
        # Plain Exception is not handled → DRF will raise 500
        assert custom_exception_handler(RuntimeError("boom"), context={}) is None

    @pytest.mark.parametrize(
        ("exc_cls", "expected_status"),
        [
            (ValidationError, 400),
            (NotFoundError, 404),
            (ConflictError, 409),
            (InsufficientStockError, 400),
        ],
    )
    def test_status_codes(self, exc_cls: type[ApplicationError], expected_status: int) -> None:
        response = custom_exception_handler(exc_cls("msg"), context={})
        assert response is not None
        assert response.status_code == expected_status
