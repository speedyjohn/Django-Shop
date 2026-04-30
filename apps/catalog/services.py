"""Business logic for the catalog app.

All write operations live here. Views and admin-facing code should call
these functions rather than touching the ORM directly. All entry points
accept keyword-only arguments and run inside :func:`transaction.atomic`
where they mutate more than one row.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from django.core.files.uploadedfile import UploadedFile
from django.db import transaction

from apps.catalog.models import Category, Product, ProductImage
from apps.catalog.selectors import product_get_by_id
from core.exceptions import ConflictError, NotFoundError, ValidationError
from core.utils import unique_slug


# --------------------------------------------------------------------------- #
# Categories
# --------------------------------------------------------------------------- #
@transaction.atomic
def category_create(
    *,
    name: str,
    slug: str | None = None,
    description: str = "",
    is_active: bool = True,
) -> Category:
    """Create a new category.

    Raises:
        ConflictError: Category with the same name or slug exists.
    """
    if Category.objects.filter(name__iexact=name).exists():
        raise ConflictError(
            "Category with this name already exists.",
            code="CATEGORY_NAME_TAKEN",
            details={"name": name},
        )
    resolved_slug = slug or unique_slug(model=Category, value=name)
    if slug and Category.objects.filter(slug=resolved_slug).exists():
        raise ConflictError(
            "Category with this slug already exists.",
            code="CATEGORY_SLUG_TAKEN",
            details={"slug": resolved_slug},
        )
    return Category.objects.create(
        name=name,
        slug=resolved_slug,
        description=description,
        is_active=is_active,
    )


ALLOWED_CATEGORY_UPDATE_FIELDS = frozenset({"name", "slug", "description", "is_active"})


@transaction.atomic
def category_update(*, category: Category, data: dict[str, Any]) -> Category:
    """Apply partial updates to a category."""
    updated = []
    for field in ALLOWED_CATEGORY_UPDATE_FIELDS & data.keys():
        setattr(category, field, data[field])
        updated.append(field)
    if updated:
        updated.append("updated_at")
        category.save(update_fields=updated)
    return category


@transaction.atomic
def category_delete(*, category: Category) -> None:
    """Soft-delete: flip ``is_active`` to False.

    Hard deletes are refused because products reference categories with
    ``on_delete=PROTECT``.
    """
    if not category.is_active:
        return
    category.is_active = False
    category.save(update_fields=("is_active", "updated_at"))


# --------------------------------------------------------------------------- #
# Products
# --------------------------------------------------------------------------- #
@transaction.atomic
def product_create(
    *,
    category_id: str,
    name: str,
    price: Decimal,
    stock: int = 0,
    description: str = "",
    slug: str | None = None,
    attributes: dict[str, Any] | None = None,
    main_image: UploadedFile | None = None,
    is_active: bool = True,
) -> Product:
    """Create a new product.

    Raises:
        NotFoundError: Unknown category.
        ValidationError: Negative price or stock.
        ConflictError: Slug already taken.
    """
    if price < 0:
        raise ValidationError("Price must be non-negative.", code="INVALID_PRICE")
    if stock < 0:
        raise ValidationError("Stock must be non-negative.", code="INVALID_STOCK")

    category = Category.objects.filter(pk=category_id).first()
    if category is None:
        raise NotFoundError(
            "Category not found.",
            code="CATEGORY_NOT_FOUND",
            details={"category_id": str(category_id)},
        )

    resolved_slug = slug or unique_slug(model=Product, value=name)
    if slug and Product.objects.filter(slug=resolved_slug).exists():
        raise ConflictError(
            "Product with this slug already exists.",
            code="PRODUCT_SLUG_TAKEN",
            details={"slug": resolved_slug},
        )

    return Product.objects.create(
        category=category,
        name=name,
        slug=resolved_slug,
        description=description,
        price=price,
        stock=stock,
        attributes=attributes or {},
        main_image=main_image or "",
        is_active=is_active,
    )


ALLOWED_PRODUCT_UPDATE_FIELDS = frozenset(
    {
        "name",
        "slug",
        "description",
        "price",
        "stock",
        "attributes",
        "main_image",
        "is_active",
    }
)


@transaction.atomic
def product_update(
    *,
    product: Product,
    data: dict[str, Any],
) -> Product:
    """Apply partial updates to a product.

    ``category`` is accepted as ``category_id`` only (to avoid client-side
    confusion about which object is being referenced) and is validated to
    point at an existing category.
    """
    updated = []

    if "category_id" in data:
        category = Category.objects.filter(pk=data["category_id"]).first()
        if category is None:
            raise NotFoundError(
                "Category not found.",
                code="CATEGORY_NOT_FOUND",
                details={"category_id": str(data["category_id"])},
            )
        product.category = category
        updated.append("category")

    if "price" in data and data["price"] < 0:
        raise ValidationError("Price must be non-negative.", code="INVALID_PRICE")
    if "stock" in data and data["stock"] < 0:
        raise ValidationError("Stock must be non-negative.", code="INVALID_STOCK")

    for field in ALLOWED_PRODUCT_UPDATE_FIELDS & data.keys():
        setattr(product, field, data[field])
        updated.append(field)

    if updated:
        updated.append("updated_at")
        product.save(update_fields=updated)
    return product


@transaction.atomic
def product_delete(*, product: Product) -> None:
    """Soft-delete: flip ``is_active`` to False."""
    if not product.is_active:
        return
    product.is_active = False
    product.save(update_fields=("is_active", "updated_at"))


# --------------------------------------------------------------------------- #
# Product images
# --------------------------------------------------------------------------- #
@transaction.atomic
def product_image_add(
    *,
    product: Product,
    image: UploadedFile,
    order: int = 0,
) -> ProductImage:
    return ProductImage.objects.create(product=product, image=image, order=order)


@transaction.atomic
def product_image_delete(*, image: ProductImage) -> None:
    image.delete()


# --------------------------------------------------------------------------- #
# Stock primitives (reused by orders app)
# --------------------------------------------------------------------------- #
def product_get_for_update(*, product_id: str) -> Product:
    """Row-lock a product for stock-sensitive operations.

    Must be called inside a transaction.
    """
    product = product_get_by_id(product_id=product_id)
    if product is None:
        raise NotFoundError(
            "Product not found.",
            code="PRODUCT_NOT_FOUND",
            details={"product_id": str(product_id)},
        )
    # Re-select with SELECT FOR UPDATE
    return Product.objects.select_for_update().get(pk=product.pk)


# --------------------------------------------------------------------------- #
# Bulk import from CSV / Excel
# --------------------------------------------------------------------------- #
import json as _json  # noqa: E402 — kept local to this section
import typing as _t  # noqa: E402

from apps.catalog.selectors import category_get_by_slug  # noqa: E402

_REQUIRED_IMPORT_COLUMNS = (
    "name",
    "category_slug",
    "price",
    "stock",
)
_ALL_IMPORT_COLUMNS = (
    *_REQUIRED_IMPORT_COLUMNS,
    "description",
    "attributes",
    "main_image_url",
    "slug",
    "is_active",
)


def _parse_row(row: dict[str, _t.Any]) -> dict[str, _t.Any]:
    """Normalize a raw CSV/Excel row into service-kwargs.

    Raises:
        ValueError: The row is malformed.
    """
    missing = [c for c in _REQUIRED_IMPORT_COLUMNS if not row.get(c)]
    if missing:
        raise ValueError(f"Missing required column(s): {', '.join(missing)}")

    try:
        price = Decimal(str(row["price"]))
    except Exception as exc:
        raise ValueError(f"Invalid price: {row['price']!r}") from exc
    if price < 0:
        raise ValueError("Price must be non-negative.")

    try:
        stock = int(row["stock"])
    except Exception as exc:
        raise ValueError(f"Invalid stock: {row['stock']!r}") from exc
    if stock < 0:
        raise ValueError("Stock must be non-negative.")

    attributes_raw = row.get("attributes")
    if attributes_raw in (None, "", "{}"):
        attributes: dict[str, _t.Any] = {}
    elif isinstance(attributes_raw, dict):
        attributes = attributes_raw
    else:
        try:
            parsed = _json.loads(attributes_raw)
        except Exception as exc:
            raise ValueError(f"Invalid attributes JSON: {attributes_raw!r}") from exc
        if not isinstance(parsed, dict):
            raise ValueError("attributes must be a JSON object.")
        attributes = parsed

    category = category_get_by_slug(slug=row["category_slug"], only_active=False)
    if category is None:
        raise ValueError(f"Unknown category_slug: {row['category_slug']!r}")

    is_active_raw = row.get("is_active")
    if is_active_raw in (None, ""):
        is_active = True
    else:
        is_active = str(is_active_raw).strip().lower() in {"1", "true", "yes", "y", "t"}

    return {
        "name": str(row["name"]).strip(),
        "category_id": str(category.pk),
        "description": str(row.get("description") or "").strip(),
        "price": price,
        "stock": stock,
        "attributes": attributes,
        "slug": (str(row["slug"]).strip() or None) if row.get("slug") else None,
        "is_active": is_active,
    }


def products_import(
    *,
    file_stream: _t.BinaryIO,
    file_extension: str,
    strict: bool = False,
) -> dict[str, _t.Any]:
    """Import products from a CSV / Excel stream.

    Args:
        file_stream: Binary stream of the uploaded file.
        file_extension: ``"csv"``, ``"xlsx"``, or ``"xls"``.
        strict: If True, any row-level error aborts the whole import —
            the transaction rolls back and ``created`` will be 0. If
            False (default), good rows are kept and bad ones are
            reported in ``errors``.

    Returns:
        ``{"created": <int>, "errors": [{"row": <int>, "error": <str>}, ...]}``

    Raises:
        ValidationError: File cannot be parsed or the extension is
            unsupported.
    """
    import pandas as pd  # imported lazily — heavy dependency

    ext = file_extension.lower().lstrip(".")
    try:
        if ext == "csv":
            df = pd.read_csv(file_stream)
        elif ext in {"xlsx", "xls"}:
            df = pd.read_excel(file_stream)
        else:
            raise ValidationError(
                f"Unsupported file extension '{ext}'.",
                code="UNSUPPORTED_FILE_FORMAT",
                details={"extension": ext},
            )
    except ValidationError:
        raise
    except Exception as exc:
        raise ValidationError(
            "File could not be parsed.",
            code="INVALID_FILE",
            details={"reason": str(exc)},
        ) from exc

    # Replace pandas NaN with None so `.get()` with fallback works.
    df = df.where(df.notna(), None)

    errors: list[dict[str, _t.Any]] = []
    created_count = 0

    # When strict: wrap everything in a single transaction; rollback at the
    # end if any error happened. When non-strict: each row gets its own
    # savepoint so one bad row does not poison the batch.
    if strict:
        try:
            with transaction.atomic():
                for idx, raw in enumerate(df.to_dict(orient="records")):
                    try:
                        kwargs = _parse_row(raw)
                        product_create(**kwargs)
                        created_count += 1
                    except (ValueError, ValidationError, ConflictError, NotFoundError) as exc:
                        errors.append({"row": idx + 2, "error": str(exc)})
                        raise
        except (ValueError, ValidationError, ConflictError, NotFoundError):
            # Aborted: rollback already happened. Report the collected errors.
            return {"created": 0, "errors": errors}
    else:
        for idx, raw in enumerate(df.to_dict(orient="records")):
            try:
                with transaction.atomic():
                    kwargs = _parse_row(raw)
                    product_create(**kwargs)
                created_count += 1
            except (ValueError, ValidationError, ConflictError, NotFoundError) as exc:
                errors.append({"row": idx + 2, "error": str(exc)})

    return {"created": created_count, "errors": errors}
