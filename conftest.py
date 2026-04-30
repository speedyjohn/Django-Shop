"""Project-wide pytest configuration.

Fixtures defined here are visible to every test in the repository,
including those under ``apps/<app>/tests/``. Narrower fixtures (factories
for a specific app) live in ``apps/<app>/tests/conftest.py``.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import factory
import pytest
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken


# --------------------------------------------------------------------------- #
# HTTP client
# --------------------------------------------------------------------------- #
@pytest.fixture
def api_client() -> APIClient:
    """Unauthenticated DRF test client."""
    return APIClient()


# --------------------------------------------------------------------------- #
# User factories / fixtures
#
# Defined here (not in apps/users/tests/conftest.py) so tests in other
# apps — catalog, cart, orders, reviews — can authenticate as a user or
# a staff user without importing the factory directly.
# --------------------------------------------------------------------------- #
class _UserFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = "users.User"

    email = factory.Sequence(lambda n: f"user{n}@example.com")
    first_name = "Test"
    last_name = "User"
    is_email_verified = False
    is_active = True
    is_staff = False

    @classmethod
    def _create(cls, model_class: type, *args: Any, **kwargs: Any) -> Any:
        password = kwargs.pop("password", "Passw0rd!!")
        return model_class.objects.create_user(*args, password=password, **kwargs)


@pytest.fixture
def user_factory() -> type[_UserFactory]:
    return _UserFactory


@pytest.fixture
def user(db) -> Any:
    return _UserFactory()


@pytest.fixture
def verified_user(db) -> Any:
    return _UserFactory(is_email_verified=True)


@pytest.fixture
def staff_user(db) -> Any:
    return _UserFactory(is_staff=True, is_email_verified=True)


@pytest.fixture
def authenticated_client(user: Any) -> APIClient:
    client = APIClient()
    refresh = RefreshToken.for_user(user)
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh.access_token}")
    return client


@pytest.fixture
def client_for() -> Callable[[Any], APIClient]:
    """Return an API client authenticated as the given user."""

    def _build(target_user: Any) -> APIClient:
        client = APIClient()
        refresh = RefreshToken.for_user(target_user)
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh.access_token}")
        return client

    return _build


# --------------------------------------------------------------------------- #
# Catalog factories / fixtures
#
# Kept here (not in apps/catalog/tests/conftest.py) so downstream apps —
# cart, orders, reviews — can build products without importing factories.
# --------------------------------------------------------------------------- #
from decimal import Decimal  # noqa: E402


class _CategoryFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = "catalog.Category"

    name = factory.Sequence(lambda n: f"Category {n}")
    slug = factory.Sequence(lambda n: f"category-{n}")
    description = "Some description"
    is_active = True


class _ProductFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = "catalog.Product"

    category = factory.SubFactory(_CategoryFactory)
    name = factory.Sequence(lambda n: f"Product {n}")
    slug = factory.Sequence(lambda n: f"product-{n}")
    description = "Some description"
    price = Decimal("99.99")
    stock = 10
    attributes: dict = {}
    is_active = True


@pytest.fixture
def category_factory() -> type[_CategoryFactory]:
    return _CategoryFactory


@pytest.fixture
def product_factory() -> type[_ProductFactory]:
    return _ProductFactory


@pytest.fixture
def category(db) -> Any:
    return _CategoryFactory()


@pytest.fixture
def product(db, category) -> Any:
    return _ProductFactory(category=category)
