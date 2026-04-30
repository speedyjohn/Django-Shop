"""Miscellaneous helpers used across apps."""

from __future__ import annotations

import secrets
from typing import TYPE_CHECKING

from django.utils.text import slugify

if TYPE_CHECKING:
    from django.db.models import Model


def generate_token(length: int = 48) -> str:
    """Return a URL-safe random token suitable for email links.

    Args:
        length: Number of random bytes (actual string is longer after encoding).
    """
    return secrets.token_urlsafe(length)


def unique_slug(
    *,
    model: type[Model],
    value: str,
    slug_field: str = "slug",
    max_length: int = 255,
) -> str:
    """Produce a slug that is unique within ``model`` by appending a suffix.

    Args:
        model: Django model class to check uniqueness against.
        value: Source string to slugify.
        slug_field: Field name on the model that stores the slug.
        max_length: Maximum allowed slug length.

    Returns:
        A slug string guaranteed to be unique at the moment of calling.

    Note:
        This function is not race-safe on its own — rely on a DB unique
        constraint and retry on :class:`IntegrityError` for high-concurrency
        write paths.
    """
    base = slugify(value)[:max_length] or "item"
    candidate = base
    suffix = 2
    manager = model._default_manager  # type: ignore[attr-defined]
    while manager.filter(**{slug_field: candidate}).exists():
        tail = f"-{suffix}"
        candidate = f"{base[: max_length - len(tail)]}{tail}"
        suffix += 1
    return candidate
