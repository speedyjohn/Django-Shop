"""Read-only queries over the users domain.

Per the HackSoft styleguide, all database reads that are not trivial
``get_object_or_404`` style lookups live here — never in services.
"""

from __future__ import annotations

import uuid

from apps.users.models import EmailVerificationToken, PasswordResetToken, User


def user_get_by_email(*, email: str) -> User | None:
    """Return a user by email (case-insensitive), or ``None`` if not found."""
    return User.objects.filter(email__iexact=email).first()


def user_get_by_id(*, user_id: uuid.UUID | str) -> User | None:
    """Return a user by primary key, or ``None``."""
    return User.objects.filter(pk=user_id).first()


def email_verification_token_get(*, token: str) -> EmailVerificationToken | None:
    """Fetch an email verification token by its opaque string value."""
    return EmailVerificationToken.objects.select_related("user").filter(token=token).first()


def password_reset_token_get(*, token: str) -> PasswordResetToken | None:
    """Fetch a password reset token by its opaque string value."""
    return PasswordResetToken.objects.select_related("user").filter(token=token).first()
