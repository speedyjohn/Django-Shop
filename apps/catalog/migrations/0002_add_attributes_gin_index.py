"""Add GIN index on Product.attributes (PostgreSQL only).

On non-PostgreSQL databases (e.g. SQLite used in fast tests) this
migration is a no-op, since only PG supports GIN indexes on JSONB.
"""

from __future__ import annotations

from django.contrib.postgres.indexes import GinIndex
from django.db import migrations


def _is_postgres(schema_editor) -> bool:  # type: ignore[no-untyped-def]
    return schema_editor.connection.vendor == "postgresql"


def add_gin_index(apps, schema_editor):  # type: ignore[no-untyped-def]
    if not _is_postgres(schema_editor):
        return
    Product = apps.get_model("catalog", "Product")
    index = GinIndex(fields=["attributes"], name="catalog_product_attrs_gin")
    schema_editor.add_index(Product, index)


def remove_gin_index(apps, schema_editor):  # type: ignore[no-untyped-def]
    if not _is_postgres(schema_editor):
        return
    Product = apps.get_model("catalog", "Product")
    index = GinIndex(fields=["attributes"], name="catalog_product_attrs_gin")
    schema_editor.remove_index(Product, index)


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(add_gin_index, reverse_code=remove_gin_index),
    ]
