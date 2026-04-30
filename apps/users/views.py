"""HTTP views for the users app.

Views are intentionally thin: they parse the request (via input
serializers), delegate to a service or selector, then serialize the
response. They never hold business logic.
"""

from __future__ import annotations

import contextlib

from django.conf import settings
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from apps.users.serializers import (
    ChangePasswordInputSerializer,
    EmailVerificationInputSerializer,
    PasswordResetConfirmInputSerializer,
    PasswordResetRequestInputSerializer,
    ProfileUpdateInputSerializer,
    TokenPairOutputSerializer,
    UserLoginInputSerializer,
    UserOutputSerializer,
    UserRegisterInputSerializer,
)
from apps.users.services import (
    email_verification_confirm,
    password_reset_confirm,
    password_reset_request,
    user_authenticate,
    user_change_password,
    user_register,
    user_update_profile,
)
from core.exceptions import AuthenticationError

# Reused inline OpenAPI schema for endpoints that accept ``{"refresh": "..."}``.
_REFRESH_TOKEN_REQUEST_SCHEMA = {
    "application/json": {
        "type": "object",
        "properties": {"refresh": {"type": "string"}},
        "required": ["refresh"],
    }
}


def _issue_tokens(user) -> dict[str, str]:  # type: ignore[no-untyped-def]
    """Issue a fresh access+refresh token pair for ``user``."""
    refresh = RefreshToken.for_user(user)
    return {"access": str(refresh.access_token), "refresh": str(refresh)}


# --------------------------------------------------------------------------- #
# Registration
# --------------------------------------------------------------------------- #
class RegisterView(APIView):
    permission_classes = (AllowAny,)

    @extend_schema(
        tags=["auth"],
        request=UserRegisterInputSerializer,
        responses={201: UserOutputSerializer},
    )
    def post(self, request: Request) -> Response:
        serializer = UserRegisterInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = user_register(**serializer.validated_data)
        return Response(UserOutputSerializer(user).data, status=status.HTTP_201_CREATED)


# --------------------------------------------------------------------------- #
# Login / Refresh / Logout
# --------------------------------------------------------------------------- #
class LoginView(APIView):
    permission_classes = (AllowAny,)

    @extend_schema(
        tags=["auth"],
        request=UserLoginInputSerializer,
        responses={200: TokenPairOutputSerializer},
    )
    def post(self, request: Request) -> Response:
        serializer = UserLoginInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = user_authenticate(**serializer.validated_data)
        return Response(_issue_tokens(user))


class RefreshView(APIView):
    permission_classes = (AllowAny,)

    @extend_schema(
        tags=["auth"],
        request=_REFRESH_TOKEN_REQUEST_SCHEMA,
        responses={200: TokenPairOutputSerializer},
    )
    def post(self, request: Request) -> Response:
        refresh_str = request.data.get("refresh")
        if not refresh_str:
            raise AuthenticationError("Refresh token is required.", code="REFRESH_REQUIRED")
        try:
            refresh = RefreshToken(refresh_str)
        except TokenError as exc:
            raise AuthenticationError(
                "Refresh token is invalid or expired.",
                code="REFRESH_INVALID",
            ) from exc

        # Issue a fresh access token from the incoming refresh
        data: dict[str, str] = {"access": str(refresh.access_token)}

        # Rotate: blacklist the old refresh and issue a new one bound to the same user.
        if getattr(settings, "SIMPLE_JWT", {}).get("ROTATE_REFRESH_TOKENS"):
            from django.contrib.auth import get_user_model

            user_model = get_user_model()
            try:
                user = user_model.objects.get(pk=refresh["user_id"])
            except user_model.DoesNotExist as exc:
                raise AuthenticationError(
                    "User does not exist.",
                    code="USER_NOT_FOUND",
                ) from exc
            with contextlib.suppress(AttributeError):
                refresh.blacklist()
            new_refresh = RefreshToken.for_user(user)
            data["refresh"] = str(new_refresh)
        return Response(data)


class LogoutView(APIView):
    permission_classes = (IsAuthenticated,)

    @extend_schema(
        tags=["auth"],
        request=_REFRESH_TOKEN_REQUEST_SCHEMA,
        responses={204: OpenApiResponse(description="Logged out; refresh token blacklisted.")},
    )
    def post(self, request: Request) -> Response:
        refresh_str = request.data.get("refresh")
        if not refresh_str:
            raise AuthenticationError("Refresh token is required.", code="REFRESH_REQUIRED")
        try:
            RefreshToken(refresh_str).blacklist()
        except TokenError as exc:
            raise AuthenticationError(
                "Refresh token is invalid or already blacklisted.",
                code="REFRESH_INVALID",
            ) from exc
        return Response(status=status.HTTP_204_NO_CONTENT)


# --------------------------------------------------------------------------- #
# Email verification
# --------------------------------------------------------------------------- #
class EmailVerifyView(APIView):
    permission_classes = (AllowAny,)

    @extend_schema(
        tags=["auth"],
        request=EmailVerificationInputSerializer,
        responses={200: UserOutputSerializer},
    )
    def post(self, request: Request) -> Response:
        serializer = EmailVerificationInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = email_verification_confirm(token_value=serializer.validated_data["token"])
        return Response(UserOutputSerializer(user).data)


# --------------------------------------------------------------------------- #
# Password reset
# --------------------------------------------------------------------------- #
class PasswordResetRequestView(APIView):
    permission_classes = (AllowAny,)

    @extend_schema(
        tags=["auth"],
        request=PasswordResetRequestInputSerializer,
        responses={
            204: OpenApiResponse(
                description="Reset email dispatched if the address exists.",
            ),
        },
    )
    def post(self, request: Request) -> Response:
        serializer = PasswordResetRequestInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        password_reset_request(email=serializer.validated_data["email"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class PasswordResetConfirmView(APIView):
    permission_classes = (AllowAny,)

    @extend_schema(
        tags=["auth"],
        request=PasswordResetConfirmInputSerializer,
        responses={204: OpenApiResponse(description="Password updated.")},
    )
    def post(self, request: Request) -> Response:
        serializer = PasswordResetConfirmInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        password_reset_confirm(
            token_value=serializer.validated_data["token"],
            new_password=serializer.validated_data["new_password"],
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


# --------------------------------------------------------------------------- #
# Profile (/users/me)
# --------------------------------------------------------------------------- #
class MeView(APIView):
    permission_classes = (IsAuthenticated,)

    @extend_schema(tags=["users"], responses={200: UserOutputSerializer})
    def get(self, request: Request) -> Response:
        return Response(UserOutputSerializer(request.user).data)

    @extend_schema(
        tags=["users"],
        request=ProfileUpdateInputSerializer,
        responses={200: UserOutputSerializer},
    )
    def patch(self, request: Request) -> Response:
        serializer = ProfileUpdateInputSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        user = user_update_profile(user=request.user, data=serializer.validated_data)
        return Response(UserOutputSerializer(user).data)


class ChangePasswordView(APIView):
    permission_classes = (IsAuthenticated,)

    @extend_schema(
        tags=["users"],
        request=ChangePasswordInputSerializer,
        responses={204: OpenApiResponse(description="Password updated.")},
    )
    def post(self, request: Request) -> Response:
        serializer = ChangePasswordInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user_change_password(
            user=request.user,
            current_password=serializer.validated_data["current_password"],
            new_password=serializer.validated_data["new_password"],
        )
        return Response(status=status.HTTP_204_NO_CONTENT)
