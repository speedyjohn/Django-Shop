"""Read queries for the orders domain."""

from __future__ import annotations

import uuid

from django.contrib.auth import get_user_model
from django.db.models import QuerySet

from apps.orders.models import Order

User = get_user_model()


def order_list_for_user(*, user: User) -> QuerySet[Order]:  # type: ignore[valid-type]
    """All orders placed by ``user``, newest first."""
    return (
        Order.objects.filter(user=user)
        .select_related("user")
        .prefetch_related("items__product")
        .order_by("-created_at")
    )


def order_list_all() -> QuerySet[Order]:
    """Admin view: every order in the system."""
    return (
        Order.objects.select_related("user")
        .prefetch_related("items__product")
        .order_by("-created_at")
    )


def order_get_for_user(
    *,
    order_id: uuid.UUID | str,
    user: User,  # type: ignore[valid-type]
) -> Order | None:
    """Return ``user``'s order by id, or ``None`` if missing / not theirs."""
    return (
        Order.objects.select_related("user")
        .prefetch_related("items__product")
        .filter(pk=order_id, user=user)
        .first()
    )


def order_get_by_id(*, order_id: uuid.UUID | str) -> Order | None:
    """Admin lookup by id (no ownership filter)."""
    return (
        Order.objects.select_related("user")
        .prefetch_related("items__product")
        .filter(pk=order_id)
        .first()
    )


def user_has_purchased_product(
    *,
    user: User,  # type: ignore[valid-type]
    product_id: uuid.UUID | str,
) -> bool:
    """True if ``user`` has a COMPLETED order containing ``product_id``.

    Used by :mod:`apps.reviews` to gate review creation.
    """
    from apps.orders.models import OrderStatus

    return Order.objects.filter(
        user=user,
        status=OrderStatus.COMPLETED,
        items__product_id=product_id,
    ).exists()
