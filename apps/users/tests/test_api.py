"""End-to-end API tests for the users app.

Covers every endpoint mounted under ``/api/v1/auth/*`` and
``/api/v1/users/me*``. Each test asserts status code plus the unified
error envelope on negative paths so regressions in the handler are
caught too.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from django.core import mail
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.users.models import EmailVerificationToken, PasswordResetToken, User

pytestmark = pytest.mark.django_db


# --------------------------------------------------------------------------- #
# POST /auth/register/
# --------------------------------------------------------------------------- #
class TestRegister:
    url = "/api/v1/auth/register/"

    def test_happy_path(self, api_client: APIClient) -> None:
        mail.outbox.clear()
        resp = api_client.post(
            self.url,
            {
                "email": "fresh@example.com",
                "password": "Passw0rd!!",
                "first_name": "Ann",
            },
            format="json",
        )
        assert resp.status_code == status.HTTP_201_CREATED
        body = resp.json()
        assert body["email"] == "fresh@example.com"
        assert body["is_email_verified"] is False
        assert User.objects.filter(email="fresh@example.com").exists()
        assert len(mail.outbox) == 1

    def test_duplicate_email_returns_409(self, api_client: APIClient, user: User) -> None:
        resp = api_client.post(
            self.url,
            {"email": user.email, "password": "Passw0rd!!"},
            format="json",
        )
        assert resp.status_code == status.HTTP_409_CONFLICT
        assert resp.json()["error"]["code"] == "EMAIL_ALREADY_REGISTERED"

    def test_invalid_email_returns_400(self, api_client: APIClient) -> None:
        resp = api_client.post(
            self.url,
            {"email": "not-an-email", "password": "Passw0rd!!"},
            format="json",
        )
        assert resp.status_code == status.HTTP_400_BAD_REQUEST
        assert resp.json()["error"]["code"] == "VALIDATION_ERROR"

    def test_short_password_returns_400(self, api_client: APIClient) -> None:
        resp = api_client.post(
            self.url,
            {"email": "a@b.com", "password": "short"},
            format="json",
        )
        assert resp.status_code == status.HTTP_400_BAD_REQUEST


# --------------------------------------------------------------------------- #
# POST /auth/login/
# --------------------------------------------------------------------------- #
class TestLogin:
    url = "/api/v1/auth/login/"

    def test_returns_token_pair(self, api_client: APIClient, user: User) -> None:
        resp = api_client.post(
            self.url,
            {"email": user.email, "password": "Passw0rd!!"},
            format="json",
        )
        assert resp.status_code == status.HTTP_200_OK
        body = resp.json()
        assert "access" in body
        assert "refresh" in body
        assert body["access"]
        assert body["refresh"]

    def test_wrong_password_returns_401(self, api_client: APIClient, user: User) -> None:
        resp = api_client.post(
            self.url,
            {"email": user.email, "password": "wrong"},
            format="json",
        )
        assert resp.status_code == status.HTTP_401_UNAUTHORIZED
        assert resp.json()["error"]["code"] == "INVALID_CREDENTIALS"

    def test_missing_fields_returns_400(self, api_client: APIClient) -> None:
        resp = api_client.post(self.url, {}, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST


# --------------------------------------------------------------------------- #
# POST /auth/refresh/
# --------------------------------------------------------------------------- #
class TestRefresh:
    url = "/api/v1/auth/refresh/"

    def test_rotates_and_issues_new_access(self, api_client: APIClient, user: User) -> None:
        refresh = RefreshToken.for_user(user)
        resp = api_client.post(self.url, {"refresh": str(refresh)}, format="json")
        assert resp.status_code == status.HTTP_200_OK
        body = resp.json()
        assert "access" in body
        # Rotation is enabled in settings, so we should get a new refresh too
        assert "refresh" in body
        assert body["refresh"] != str(refresh)

    def test_missing_refresh_returns_401(self, api_client: APIClient) -> None:
        resp = api_client.post(self.url, {}, format="json")
        assert resp.status_code == status.HTTP_401_UNAUTHORIZED
        assert resp.json()["error"]["code"] == "REFRESH_REQUIRED"

    def test_invalid_refresh_returns_401(self, api_client: APIClient) -> None:
        resp = api_client.post(self.url, {"refresh": "not-a-token"}, format="json")
        assert resp.status_code == status.HTTP_401_UNAUTHORIZED
        assert resp.json()["error"]["code"] == "REFRESH_INVALID"


# --------------------------------------------------------------------------- #
# POST /auth/logout/
# --------------------------------------------------------------------------- #
class TestLogout:
    url = "/api/v1/auth/logout/"

    def test_blacklists_refresh(self, client_for, user: User) -> None:
        client = client_for(user)
        refresh = RefreshToken.for_user(user)
        resp = client.post(self.url, {"refresh": str(refresh)}, format="json")
        assert resp.status_code == status.HTTP_204_NO_CONTENT

        # Using the blacklisted refresh should now fail
        fresh_client = APIClient()
        resp2 = fresh_client.post("/api/v1/auth/refresh/", {"refresh": str(refresh)}, format="json")
        assert resp2.status_code == status.HTTP_401_UNAUTHORIZED

    def test_requires_authentication(self, api_client: APIClient) -> None:
        resp = api_client.post(self.url, {"refresh": "x"}, format="json")
        assert resp.status_code == status.HTTP_401_UNAUTHORIZED

    def test_missing_refresh_returns_401(self, client_for, user: User) -> None:
        resp = client_for(user).post(self.url, {}, format="json")
        assert resp.status_code == status.HTTP_401_UNAUTHORIZED
        assert resp.json()["error"]["code"] == "REFRESH_REQUIRED"


# --------------------------------------------------------------------------- #
# POST /auth/verify-email/
# --------------------------------------------------------------------------- #
class TestVerifyEmail:
    url = "/api/v1/auth/verify-email/"

    def test_marks_user_verified(self, api_client: APIClient, user: User) -> None:
        token = EmailVerificationToken.objects.create(
            user=user,
            token="verify-me",
            expires_at=timezone.now() + timedelta(hours=1),
        )
        resp = api_client.post(self.url, {"token": token.token}, format="json")
        assert resp.status_code == status.HTTP_200_OK
        assert resp.json()["is_email_verified"] is True

    def test_unknown_token_returns_404(self, api_client: APIClient) -> None:
        resp = api_client.post(self.url, {"token": "nope"}, format="json")
        assert resp.status_code == status.HTTP_404_NOT_FOUND
        assert resp.json()["error"]["code"] == "TOKEN_NOT_FOUND"

    def test_expired_token_returns_400(self, api_client: APIClient, user: User) -> None:
        EmailVerificationToken.objects.create(
            user=user,
            token="old",
            expires_at=timezone.now() - timedelta(seconds=1),
        )
        resp = api_client.post(self.url, {"token": "old"}, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST
        assert resp.json()["error"]["code"] == "TOKEN_INVALID"


# --------------------------------------------------------------------------- #
# POST /auth/password-reset/
# --------------------------------------------------------------------------- #
class TestPasswordResetRequest:
    url = "/api/v1/auth/password-reset/"

    def test_sends_email_for_known_user(self, api_client: APIClient, user: User) -> None:
        mail.outbox.clear()
        resp = api_client.post(self.url, {"email": user.email}, format="json")
        assert resp.status_code == status.HTTP_204_NO_CONTENT
        assert len(mail.outbox) == 1
        assert PasswordResetToken.objects.filter(user=user).exists()

    def test_silent_for_unknown_user(self, api_client: APIClient) -> None:
        mail.outbox.clear()
        resp = api_client.post(self.url, {"email": "ghost@example.com"}, format="json")
        # Same 204 to prevent user enumeration
        assert resp.status_code == status.HTTP_204_NO_CONTENT
        assert mail.outbox == []


# --------------------------------------------------------------------------- #
# POST /auth/password-reset-confirm/
# --------------------------------------------------------------------------- #
class TestPasswordResetConfirm:
    url = "/api/v1/auth/password-reset-confirm/"

    def test_updates_password(self, api_client: APIClient, user: User) -> None:
        PasswordResetToken.objects.create(
            user=user,
            token="reset-me",
            expires_at=timezone.now() + timedelta(hours=1),
        )
        resp = api_client.post(
            self.url,
            {"token": "reset-me", "new_password": "Brandn3w!!"},
            format="json",
        )
        assert resp.status_code == status.HTTP_204_NO_CONTENT
        user.refresh_from_db()
        assert user.check_password("Brandn3w!!")

    def test_missing_token_returns_404(self, api_client: APIClient) -> None:
        resp = api_client.post(
            self.url,
            {"token": "nope", "new_password": "Brandn3w!!"},
            format="json",
        )
        assert resp.status_code == status.HTTP_404_NOT_FOUND

    def test_weak_password_returns_400(self, api_client: APIClient, user: User) -> None:
        PasswordResetToken.objects.create(
            user=user,
            token="r",
            expires_at=timezone.now() + timedelta(hours=1),
        )
        resp = api_client.post(
            self.url,
            {"token": "r", "new_password": "12345"},
            format="json",
        )
        assert resp.status_code == status.HTTP_400_BAD_REQUEST


# --------------------------------------------------------------------------- #
# GET/PATCH /users/me/
# --------------------------------------------------------------------------- #
class TestMe:
    url = "/api/v1/users/me/"

    def test_get_returns_self(self, client_for, user: User) -> None:
        resp = client_for(user).get(self.url)
        assert resp.status_code == status.HTTP_200_OK
        assert resp.json()["email"] == user.email

    def test_get_requires_auth(self, api_client: APIClient) -> None:
        resp = api_client.get(self.url)
        assert resp.status_code == status.HTTP_401_UNAUTHORIZED

    def test_patch_updates_profile(self, client_for, user: User) -> None:
        resp = client_for(user).patch(
            self.url,
            {"first_name": "Ann", "phone": "+1-555-0100"},
            format="json",
        )
        assert resp.status_code == status.HTTP_200_OK
        body = resp.json()
        assert body["first_name"] == "Ann"
        assert body["phone"] == "+1-555-0100"
        user.refresh_from_db()
        assert user.first_name == "Ann"

    def test_patch_ignores_readonly_fields(self, client_for, user: User) -> None:
        resp = client_for(user).patch(
            self.url,
            {"email": "hacked@example.com", "is_staff": True, "first_name": "X"},
            format="json",
        )
        assert resp.status_code == status.HTTP_200_OK
        user.refresh_from_db()
        # Email and is_staff should not have changed — only allowed fields
        assert user.email != "hacked@example.com"
        assert user.is_staff is False
        assert user.first_name == "X"


# --------------------------------------------------------------------------- #
# POST /users/me/change-password/
# --------------------------------------------------------------------------- #
class TestChangePassword:
    url = "/api/v1/users/me/change-password/"

    def test_happy_path(self, client_for, user: User) -> None:
        resp = client_for(user).post(
            self.url,
            {"current_password": "Passw0rd!!", "new_password": "Brandn3w!!"},
            format="json",
        )
        assert resp.status_code == status.HTTP_204_NO_CONTENT
        user.refresh_from_db()
        assert user.check_password("Brandn3w!!")

    def test_wrong_current_password(self, client_for, user: User) -> None:
        resp = client_for(user).post(
            self.url,
            {"current_password": "wrong", "new_password": "Brandn3w!!"},
            format="json",
        )
        assert resp.status_code == status.HTTP_401_UNAUTHORIZED
        assert resp.json()["error"]["code"] == "INVALID_CREDENTIALS"

    def test_weak_new_password(self, client_for, user: User) -> None:
        # Passes serializer's min_length=8 but fails Django's NumericPasswordValidator
        resp = client_for(user).post(
            self.url,
            {"current_password": "Passw0rd!!", "new_password": "12345678"},
            format="json",
        )
        assert resp.status_code == status.HTTP_400_BAD_REQUEST
        assert resp.json()["error"]["code"] == "WEAK_PASSWORD"

    def test_requires_auth(self, api_client: APIClient) -> None:
        resp = api_client.post(self.url, {}, format="json")
        assert resp.status_code == status.HTTP_401_UNAUTHORIZED


# --------------------------------------------------------------------------- #
# URL routing smoke test
# --------------------------------------------------------------------------- #
class TestUrlRouting:
    @pytest.mark.parametrize(
        "name",
        [
            "auth-register",
            "auth-login",
            "auth-refresh",
            "auth-logout",
            "auth-verify-email",
            "auth-password-reset",
            "auth-password-reset-confirm",
            "users-me",
            "users-change-password",
        ],
    )
    def test_url_resolvable(self, name: str) -> None:
        assert reverse(name).startswith("/api/v1/")
