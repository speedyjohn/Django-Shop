"""Tests for users selectors."""

from __future__ import annotations

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.users.models import EmailVerificationToken, PasswordResetToken, User
from apps.users.selectors import (
    email_verification_token_get,
    password_reset_token_get,
    user_get_by_email,
    user_get_by_id,
)

pytestmark = pytest.mark.django_db


class TestUserSelectors:
    def test_get_by_email_case_insensitive(self, user: User) -> None:
        found = user_get_by_email(email=user.email.upper())
        assert found is not None
        assert found.pk == user.pk

    def test_get_by_email_missing(self) -> None:
        assert user_get_by_email(email="nobody@example.com") is None

    def test_get_by_id(self, user: User) -> None:
        assert user_get_by_id(user_id=user.pk) == user


class TestTokenSelectors:
    def test_email_verification_token_lookup(self, user: User) -> None:
        token = EmailVerificationToken.objects.create(
            user=user,
            token="x",
            expires_at=timezone.now() + timedelta(hours=1),
        )
        found = email_verification_token_get(token="x")
        assert found is not None
        assert found.pk == token.pk
        assert email_verification_token_get(token="missing") is None

    def test_password_reset_token_lookup(self, user: User) -> None:
        PasswordResetToken.objects.create(
            user=user,
            token="r",
            expires_at=timezone.now() + timedelta(hours=1),
        )
        assert password_reset_token_get(token="r") is not None
        assert password_reset_token_get(token="missing") is None
