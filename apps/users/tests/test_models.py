"""Tests for users models and managers."""

from __future__ import annotations

from datetime import timedelta

import pytest
from django.db.utils import IntegrityError
from django.utils import timezone

from apps.users.models import EmailVerificationToken, User

pytestmark = pytest.mark.django_db


class TestUserModel:
    def test_email_is_username_field(self) -> None:
        assert User.USERNAME_FIELD == "email"
        assert User.REQUIRED_FIELDS == []

    def test_full_name_falls_back_to_email(self) -> None:
        u = User.objects.create_user(email="a@b.com", password="Passw0rd!!")
        assert u.full_name == "a@b.com"
        u.first_name = "Ann"
        u.last_name = "Li"
        assert u.full_name == "Ann Li"

    def test_email_unique(self) -> None:
        User.objects.create_user(email="dup@example.com", password="Passw0rd!!")
        with pytest.raises(IntegrityError):
            User.objects.create_user(email="dup@example.com", password="Passw0rd!!")

    def test_create_user_defaults(self) -> None:
        u = User.objects.create_user(email="x@y.com", password="Passw0rd!!")
        assert u.is_active is True
        assert u.is_staff is False
        assert u.is_email_verified is False
        assert u.check_password("Passw0rd!!")

    def test_create_superuser(self) -> None:
        u = User.objects.create_superuser(email="admin@example.com", password="Passw0rd!!")
        assert u.is_staff is True
        assert u.is_superuser is True
        assert u.is_email_verified is True


class TestEmailVerificationToken:
    def test_is_valid_when_fresh(self, user: User) -> None:
        token = EmailVerificationToken.objects.create(
            user=user,
            token="abc",
            expires_at=timezone.now() + timedelta(hours=1),
        )
        assert token.is_valid() is True

    def test_is_invalid_when_expired(self, user: User) -> None:
        token = EmailVerificationToken.objects.create(
            user=user,
            token="abc",
            expires_at=timezone.now() - timedelta(seconds=1),
        )
        assert token.is_expired() is True
        assert token.is_valid() is False

    def test_is_invalid_when_used(self, user: User) -> None:
        token = EmailVerificationToken.objects.create(
            user=user,
            token="abc",
            expires_at=timezone.now() + timedelta(hours=1),
        )
        token.mark_used()
        assert token.is_used() is True
        assert token.is_valid() is False
