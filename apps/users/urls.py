"""URL configuration for the users app.

The prefix ``/api/v1/`` is applied once in :mod:`api.v1.urls` — here we
only mount the two sub-trees ``auth/`` and ``users/``.
"""

from __future__ import annotations

from django.urls import include, path

from apps.users.views import (
    ChangePasswordView,
    EmailVerifyView,
    LoginView,
    LogoutView,
    MeView,
    PasswordResetConfirmView,
    PasswordResetRequestView,
    RefreshView,
    RegisterView,
)

auth_urlpatterns = [
    path("register/", RegisterView.as_view(), name="auth-register"),
    path("login/", LoginView.as_view(), name="auth-login"),
    path("refresh/", RefreshView.as_view(), name="auth-refresh"),
    path("logout/", LogoutView.as_view(), name="auth-logout"),
    path("verify-email/", EmailVerifyView.as_view(), name="auth-verify-email"),
    path("password-reset/", PasswordResetRequestView.as_view(), name="auth-password-reset"),
    path(
        "password-reset-confirm/",
        PasswordResetConfirmView.as_view(),
        name="auth-password-reset-confirm",
    ),
]

users_urlpatterns = [
    path("me/", MeView.as_view(), name="users-me"),
    path("me/change-password/", ChangePasswordView.as_view(), name="users-change-password"),
]

urlpatterns = [
    path("auth/", include(auth_urlpatterns)),
    path("users/", include(users_urlpatterns)),
]
