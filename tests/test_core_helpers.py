"""Tests for core.mixins and core.utils helpers."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from rest_framework import serializers
from rest_framework.exceptions import ValidationError as DrfValidationError

from core.mixins import SerializerContextMixin, validate_serializer
from core.utils import generate_token, unique_slug


class _SampleSerializer(serializers.Serializer):
    name = serializers.CharField()
    amount = serializers.IntegerField(min_value=0)


class TestValidateSerializer:
    def test_returns_validated_data(self) -> None:
        req = SimpleNamespace(data={"name": "foo", "amount": 7})
        result = validate_serializer(_SampleSerializer, req)
        assert result == {"name": "foo", "amount": 7}

    def test_raises_on_invalid(self) -> None:
        req = SimpleNamespace(data={"name": "foo", "amount": -1})
        with pytest.raises(DrfValidationError):
            validate_serializer(_SampleSerializer, req)


class TestSerializerContextMixin:
    def test_returns_request_and_view(self) -> None:
        class _View(SerializerContextMixin):
            def __init__(self) -> None:
                self.request = SimpleNamespace(user=None)

        view = _View()
        ctx = view.get_serializer_context()
        assert ctx["request"] is view.request
        assert ctx["view"] is view


class TestGenerateToken:
    def test_returns_non_empty_string(self) -> None:
        token = generate_token()
        assert isinstance(token, str)
        assert len(token) >= 20

    def test_length_argument_changes_output(self) -> None:
        short = generate_token(8)
        long_ = generate_token(48)
        assert len(short) < len(long_)

    def test_each_call_returns_different_value(self) -> None:
        assert generate_token() != generate_token()


@pytest.mark.django_db
class TestUniqueSlug:
    def test_generates_slug_when_none_exists(self, category_factory) -> None:
        from apps.catalog.models import Category

        slug = unique_slug(model=Category, value="New Laptops")
        assert slug == "new-laptops"

    def test_appends_suffix_when_taken(self, category_factory) -> None:
        from apps.catalog.models import Category

        category_factory(name="Same Name", slug="same-name")
        slug = unique_slug(model=Category, value="Same Name")
        assert slug == "same-name-2"

    def test_increments_when_multiple_taken(self, category_factory) -> None:
        from apps.catalog.models import Category

        category_factory(name="X A", slug="conflict")
        category_factory(name="X B", slug="conflict-2")
        slug = unique_slug(model=Category, value="conflict")
        assert slug == "conflict-3"
