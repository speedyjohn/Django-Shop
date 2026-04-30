"""Domain models for the users app.

- :class:`User`: custom user with email login and UUID primary key.
- :class:`EmailVerificationToken`: one-time token for email confirmation.
- :class:`PasswordResetToken`: one-time token for password reset flow.
"""

from __future__ import annotations

import uuid
from datetime import timedelta

from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.db import models
from django.utils import timezone

from apps.users.managers import UserManager
from core.models import BaseModel


class User(AbstractBaseUser, PermissionsMixin):
    """Application user.

    ``email`` is the natural key / login; ``username`` is not used. UUID
    primary key so that user ids can be safely exposed in URLs.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    email = models.EmailField(unique=True)

    first_name = models.CharField(max_length=150, blank=True)
    last_name = models.CharField(max_length=150, blank=True)
    phone = models.CharField(max_length=32, blank=True)
    birth_date = models.DateField(null=True, blank=True)

    is_email_verified = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: list[str] = []

    class Meta:
        verbose_name = "User"
        verbose_name_plural = "Users"
        ordering = ("-created_at",)

    def __str__(self) -> str:  # pragma: no cover - trivial
        return self.email

    @property
    def full_name(self) -> str:
        """Return full name or fall back to email."""
        name = f"{self.first_name} {self.last_name}".strip()
        return name or self.email


class _OneTimeToken(BaseModel):
    """Abstract base for one-time tokens (verification / password reset)."""

    user = models.ForeignKey(
        "users.User",
        on_delete=models.CASCADE,
        related_name="+",
    )
    token = models.CharField(max_length=128, unique=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        abstract = True
        indexes = [models.Index(fields=("token",))]

    def is_expired(self) -> bool:
        return timezone.now() >= self.expires_at

    def is_used(self) -> bool:
        return self.used_at is not None

    def is_valid(self) -> bool:
        return not (self.is_expired() or self.is_used())

    def mark_used(self) -> None:
        self.used_at = timezone.now()
        self.save(update_fields=("used_at", "updated_at"))


class EmailVerificationToken(_OneTimeToken):
    """Token sent to new users to confirm their email address."""

    DEFAULT_LIFETIME = timedelta(hours=48)

    user = models.ForeignKey(
        "users.User",
        on_delete=models.CASCADE,
        related_name="email_verification_tokens",
    )

    class Meta(_OneTimeToken.Meta):
        verbose_name = "Email verification token"
        verbose_name_plural = "Email verification tokens"


class PasswordResetToken(_OneTimeToken):
    """Token emailed to users who requested a password reset."""

    DEFAULT_LIFETIME = timedelta(hours=2)

    user = models.ForeignKey(
        "users.User",
        on_delete=models.CASCADE,
        related_name="password_reset_tokens",
    )

    class Meta(_OneTimeToken.Meta):
        verbose_name = "Password reset token"
        verbose_name_plural = "Password reset tokens"
