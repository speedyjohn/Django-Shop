"""Tests for core.permissions."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from rest_framework.permissions import SAFE_METHODS

from core.permissions import (
    IsAdmin,
    IsAdminOrReadOnly,
    IsAuthenticatedAndEmailVerified,
    IsOwner,
)

pytestmark = pytest.mark.django_db


def _req(user, method="GET"):
    return SimpleNamespace(user=user, method=method)


class TestIsOwner:
    def test_true_when_user_owns_object(self, user) -> None:
        obj = SimpleNamespace(user=user)
        assert IsOwner().has_object_permission(_req(user), None, obj) is True

    def test_false_for_different_user(self, user, user_factory) -> None:
        obj = SimpleNamespace(user=user)
        other = user_factory()
        assert IsOwner().has_object_permission(_req(other), None, obj) is False

    def test_handles_user_itself_as_owner(self, user) -> None:
        # When the object is the User itself (no ``.user`` attr), compare directly
        assert IsOwner().has_object_permission(_req(user), None, user) is True

    def test_none_object_returns_false(self, user) -> None:
        assert IsOwner().has_object_permission(_req(user), None, None) is False


class TestIsAdminOrReadOnly:
    def test_safe_method_public(self, user) -> None:
        for method in SAFE_METHODS:
            assert IsAdminOrReadOnly().has_permission(_req(user, method), None) is True

    def test_unsafe_method_requires_staff(self, user, staff_user) -> None:
        assert IsAdminOrReadOnly().has_permission(_req(user, "POST"), None) is False
        assert IsAdminOrReadOnly().has_permission(_req(staff_user, "POST"), None) is True

    def test_anonymous_blocked_on_unsafe(self) -> None:
        anon = SimpleNamespace(is_authenticated=False, is_staff=False)
        assert IsAdminOrReadOnly().has_permission(_req(anon, "POST"), None) is False


class TestIsAdmin:
    def test_staff_allowed(self, staff_user) -> None:
        assert IsAdmin().has_permission(_req(staff_user), None) is True

    def test_regular_user_blocked(self, user) -> None:
        assert IsAdmin().has_permission(_req(user), None) is False

    def test_anonymous_blocked(self) -> None:
        anon = SimpleNamespace(is_authenticated=False, is_staff=False)
        assert IsAdmin().has_permission(_req(anon), None) is False


class TestIsAuthenticatedAndEmailVerified:
    def test_verified_user_allowed(self, verified_user) -> None:
        assert IsAuthenticatedAndEmailVerified().has_permission(_req(verified_user), None) is True

    def test_unverified_user_blocked(self, user) -> None:
        assert IsAuthenticatedAndEmailVerified().has_permission(_req(user), None) is False

    def test_anonymous_blocked(self) -> None:
        anon = SimpleNamespace(is_authenticated=False, is_email_verified=False)
        assert IsAuthenticatedAndEmailVerified().has_permission(_req(anon), None) is False
