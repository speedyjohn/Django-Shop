"""Tests for the product bulk-import feature."""

from __future__ import annotations

import io
import json

import pytest
from rest_framework import status

from apps.catalog.models import Product
from apps.catalog.services import products_import

pytestmark = pytest.mark.django_db


def _csv_stream(header: str, rows: list[str]) -> io.BytesIO:
    content = "\n".join([header, *rows]) + "\n"
    return io.BytesIO(content.encode("utf-8"))


# =========================================================================== #
# Service
# =========================================================================== #
class TestProductsImportService:
    def test_happy_path_csv(self, category_factory) -> None:
        cat = category_factory(slug="laptops")
        attrs = json.dumps({"ram": "16GB"}).replace('"', '""')
        stream = _csv_stream(
            "name,category_slug,price,stock,description,attributes",
            [
                f'MacBook,laptops,2499.00,5,Nice laptop,"{attrs}"',
                f'Dell XPS,laptops,1799.50,3,Solid machine,"{attrs}"',
            ],
        )
        result = products_import(file_stream=stream, file_extension="csv", strict=False)
        assert result["created"] == 2
        assert result["errors"] == []
        assert Product.objects.filter(category=cat).count() == 2
        p = Product.objects.get(name="MacBook")
        assert p.attributes == {"ram": "16GB"}

    def test_non_strict_reports_bad_rows_and_keeps_good_ones(self, category_factory) -> None:
        category_factory(slug="laptops")
        stream = _csv_stream(
            "name,category_slug,price,stock",
            [
                "Good,laptops,10.00,5",
                "BadCategory,unknown-slug,10.00,5",
                "Also Good,laptops,20.00,2",
                "BadPrice,laptops,not-a-number,1",
            ],
        )
        result = products_import(file_stream=stream, file_extension="csv", strict=False)
        assert result["created"] == 2
        assert len(result["errors"]) == 2
        bad_rows = [e["row"] for e in result["errors"]]
        # Header is row 1, so data rows start at 2
        assert 3 in bad_rows  # unknown-slug
        assert 5 in bad_rows  # bad price
        assert Product.objects.filter(name="Good").exists()
        assert Product.objects.filter(name="Also Good").exists()
        assert not Product.objects.filter(name="BadCategory").exists()

    def test_strict_mode_rolls_back_all(self, category_factory) -> None:
        category_factory(slug="laptops")
        stream = _csv_stream(
            "name,category_slug,price,stock",
            [
                "Good,laptops,10.00,5",
                "Bad,unknown-slug,10.00,5",
            ],
        )
        result = products_import(file_stream=stream, file_extension="csv", strict=True)
        assert result["created"] == 0
        assert result["errors"]  # at least one error reported
        assert Product.objects.count() == 0

    def test_missing_required_column(self, category_factory) -> None:
        category_factory(slug="laptops")
        stream = _csv_stream(
            "name,category_slug,stock",  # no price
            ["Thing,laptops,1"],
        )
        result = products_import(file_stream=stream, file_extension="csv", strict=False)
        assert result["created"] == 0
        assert result["errors"][0]["error"].startswith("Missing required")

    def test_invalid_attributes_json(self, category_factory) -> None:
        category_factory(slug="laptops")
        stream = _csv_stream(
            "name,category_slug,price,stock,attributes",
            ['Thing,laptops,10.00,1,"not-json"'],
        )
        result = products_import(file_stream=stream, file_extension="csv", strict=False)
        assert result["created"] == 0
        assert "attributes" in result["errors"][0]["error"].lower()

    def test_negative_price_rejected(self, category_factory) -> None:
        category_factory(slug="laptops")
        stream = _csv_stream(
            "name,category_slug,price,stock",
            ["Bad,laptops,-1.00,1"],
        )
        result = products_import(file_stream=stream, file_extension="csv", strict=False)
        assert result["created"] == 0
        assert "non-negative" in result["errors"][0]["error"].lower()

    def test_unsupported_extension_raises(self, category_factory) -> None:
        from core.exceptions import ValidationError

        stream = io.BytesIO(b"irrelevant")
        with pytest.raises(ValidationError) as exc:
            products_import(file_stream=stream, file_extension="pdf", strict=False)
        assert exc.value.code == "UNSUPPORTED_FILE_FORMAT"


# =========================================================================== #
# API
# =========================================================================== #
class TestProductsImportAPI:
    url = "/api/v1/admin/products/import/"

    def test_requires_admin(self, client_for, user, category_factory) -> None:
        category_factory(slug="laptops")
        stream = _csv_stream(
            "name,category_slug,price,stock",
            ["A,laptops,10.00,1"],
        )
        from django.core.files.uploadedfile import SimpleUploadedFile

        upload = SimpleUploadedFile("products.csv", stream.getvalue(), content_type="text/csv")
        resp = client_for(user).post(self.url, {"file": upload}, format="multipart")
        assert resp.status_code == status.HTTP_403_FORBIDDEN

    def test_sync_import_happy_path(self, client_for, staff_user, category_factory) -> None:
        category_factory(slug="laptops")
        stream = _csv_stream(
            "name,category_slug,price,stock",
            [
                "Product A,laptops,10.00,1",
                "Product B,laptops,20.00,2",
            ],
        )
        from django.core.files.uploadedfile import SimpleUploadedFile

        upload = SimpleUploadedFile("products.csv", stream.getvalue(), content_type="text/csv")
        resp = client_for(staff_user).post(self.url, {"file": upload}, format="multipart")
        assert resp.status_code == status.HTTP_200_OK
        body = resp.json()
        assert body["created"] == 2
        assert body["errors"] == []

    def test_sync_import_reports_errors(self, client_for, staff_user, category_factory) -> None:
        category_factory(slug="laptops")
        stream = _csv_stream(
            "name,category_slug,price,stock",
            [
                "Good,laptops,10.00,1",
                "Bad,unknown,10.00,1",
            ],
        )
        from django.core.files.uploadedfile import SimpleUploadedFile

        upload = SimpleUploadedFile("products.csv", stream.getvalue(), content_type="text/csv")
        resp = client_for(staff_user).post(self.url, {"file": upload}, format="multipart")
        body = resp.json()
        assert body["created"] == 1
        assert len(body["errors"]) == 1

    def test_async_import_returns_task_id(self, client_for, staff_user, category_factory) -> None:
        category_factory(slug="laptops")
        stream = _csv_stream(
            "name,category_slug,price,stock",
            ["A,laptops,10.00,1"],
        )
        from django.core.files.uploadedfile import SimpleUploadedFile

        upload = SimpleUploadedFile("products.csv", stream.getvalue(), content_type="text/csv")
        resp = client_for(staff_user).post(
            self.url,
            {"file": upload, "async_import": "true"},
            format="multipart",
        )
        assert resp.status_code == status.HTTP_202_ACCEPTED
        body = resp.json()
        assert "task_id" in body
        # Celery is eager in tests, so the product should already exist.
        assert Product.objects.filter(name="A").exists()
