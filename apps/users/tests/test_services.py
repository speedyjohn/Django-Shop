"""Tests for users business services."""

from __future__ import annotations

from datetime import timedelta

import pytest
from django.core import mail
from django.utils import timezone

from apps.users.models import EmailVerificationToken, PasswordResetToken, User
from apps.users.services import (
    email_verification_confirm,
    password_reset_confirm,
    password_reset_request,
    user_authenticate,
    user_change_password,
    user_register,
    user_update_profile,
)
from core.exceptions import (
    AuthenticationError,
    ConflictError,
    NotFoundError,
    ValidationError,
)

pytestmark = pytest.mark.django_db


class TestUserRegister:
    def test_registers_and_sends_verification_email(self) -> None:
        mail.outbox.clear()
        user = user_register(
            email="new@example.com",
            password="Passw0rd!!",
            first_name="New",
            last_name="User",
        )
        assert user.email == "new@example.com"
        assert user.is_email_verified is False
        assert user.check_password("Passw0rd!!")
        assert EmailVerificationToken.objects.filter(user=user).count() == 1
        assert len(mail.outbox) == 1
        assert "verify" in mail.outbox[0].subject.lower()

    def test_rejects_duplicate_email(self, user: User) -> None:
        with pytest.raises(ConflictError) as exc_info:
            user_register(email=user.email, password="Passw0rd!!")
        assert exc_info.value.code == "EMAIL_ALREADY_REGISTERED"

    def test_rejects_weak_password(self) -> None:
        with pytest.raises(ValidationError) as exc_info:
            user_register(email="weak@example.com", password="12345")
        assert exc_info.value.code == "WEAK_PASSWORD"


class TestUserAuthenticate:
    def test_accepts_correct_credentials(self, user: User) -> None:
        authenticated = user_authenticate(email=user.email, password="Passw0rd!!")
        assert authenticated.pk == user.pk

    def test_rejects_wrong_password(self, user: User) -> None:
        with pytest.raises(AuthenticationError) as exc_info:
            user_authenticate(email=user.email, password="wrong-password")
        assert exc_info.value.code == "INVALID_CREDENTIALS"

    def test_rejects_inactive_user(self, user: User) -> None:
        user.is_active = False
        user.save(update_fields=("is_active",))
        with pytest.raises(AuthenticationError) as exc_info:
            user_authenticate(email=user.email, password="Passw0rd!!")
        # authenticate() returns None for inactive users -> INVALID_CREDENTIALS
        assert exc_info.value.code == "INVALID_CREDENTIALS"


class TestEmailVerificationConfirm:
    def test_marks_user_verified(self, user: User) -> None:
        token = EmailVerificationToken.objects.create(
            user=user,
            token="tok-1",
            expires_at=timezone.now() + timedelta(hours=1),
        )
        result = email_verification_confirm(token_value=token.token)
        assert result.is_email_verified is True
        token.refresh_from_db()
        assert token.is_used() is True

    def test_missing_token(self) -> None:
        with pytest.raises(NotFoundError) as exc:
            email_verification_confirm(token_value="does-not-exist")
        assert exc.value.code == "TOKEN_NOT_FOUND"

    def test_expired_token(self, user: User) -> None:
        EmailVerificationToken.objects.create(
            user=user,
            token="old",
            expires_at=timezone.now() - timedelta(seconds=1),
        )
        with pytest.raises(ValidationError) as exc:
            email_verification_confirm(token_value="old")
        assert exc.value.code == "TOKEN_INVALID"

    def test_used_token(self, user: User) -> None:
        token = EmailVerificationToken.objects.create(
            user=user,
            token="tok",
            expires_at=timezone.now() + timedelta(hours=1),
        )
        token.mark_used()
        with pytest.raises(ValidationError):
            email_verification_confirm(token_value="tok")


class TestPasswordReset:
    def test_request_silent_for_unknown_email(self) -> None:
        mail.outbox.clear()
        password_reset_request(email="nobody@example.com")
        assert mail.outbox == []
        assert PasswordResetToken.objects.count() == 0

    def test_request_sends_email_for_real_user(self, user: User) -> None:
        mail.outbox.clear()
        password_reset_request(email=user.email)
        assert len(mail.outbox) == 1
        assert PasswordResetToken.objects.filter(user=user).count() == 1

    def test_confirm_updates_password(self, user: User) -> None:
        token = PasswordResetToken.objects.create(
            user=user,
            token="r1",
            expires_at=timezone.now() + timedelta(hours=1),
        )
        password_reset_confirm(token_value=token.token, new_password="NewPassw0rd!")
        user.refresh_from_db()
        assert user.check_password("NewPassw0rd!")
        token.refresh_from_db()
        assert token.is_used() is True

    def test_confirm_rejects_weak_password(self, user: User) -> None:
        PasswordResetToken.objects.create(
            user=user,
            token="r2",
            expires_at=timezone.now() + timedelta(hours=1),
        )
        with pytest.raises(ValidationError) as exc:
            password_reset_confirm(token_value="r2", new_password="1234")
        assert exc.value.code == "WEAK_PASSWORD"

    def test_confirm_missing_token(self) -> None:
        with pytest.raises(NotFoundError):
            password_reset_confirm(token_value="nope", new_password="NewPassw0rd!")


class TestProfile:
    def test_update_profile_fields(self, user: User) -> None:
        updated = user_update_profile(
            user=user,
            data={"first_name": "Ann", "phone": "+1-555", "ignored": "x"},
        )
        assert updated.first_name == "Ann"
        assert updated.phone == "+1-555"
        # Ignored field must not become an attribute
        assert not hasattr(updated, "ignored") or getattr(updated, "ignored", None) != "x"

    def test_change_password_happy_path(self, user: User) -> None:
        user_change_password(
            user=user,
            current_password="Passw0rd!!",
            new_password="NewPassw0rd!!",
        )
        user.refresh_from_db()
        assert user.check_password("NewPassw0rd!!")

    def test_change_password_wrong_current(self, user: User) -> None:
        with pytest.raises(AuthenticationError) as exc:
            user_change_password(
                user=user,
                current_password="wrong",
                new_password="NewPassw0rd!!",
            )
        assert exc.value.code == "INVALID_CREDENTIALS"

    def test_change_password_weak(self, user: User) -> None:
        with pytest.raises(ValidationError) as exc:
            user_change_password(
                user=user,
                current_password="Passw0rd!!",
                new_password="1234",
            )
        assert exc.value.code == "WEAK_PASSWORD"
