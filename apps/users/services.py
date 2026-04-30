"""Business logic for the users app.

All writes go through functions in this module. Functions take
keyword-only arguments and wrap their critical sections in
``@transaction.atomic``. Views must not touch the ORM directly for
anything other than trivial reads (for those, use selectors).
"""

from __future__ import annotations

from typing import Any

from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone

from apps.users.models import EmailVerificationToken, PasswordResetToken, User
from apps.users.selectors import (
    email_verification_token_get,
    password_reset_token_get,
    user_get_by_email,
)
from apps.users.tasks import send_password_reset_email, send_verification_email
from core.exceptions import (
    AuthenticationError,
    ConflictError,
    NotFoundError,
    ValidationError,
)
from core.utils import generate_token


# --------------------------------------------------------------------------- #
# Registration
# --------------------------------------------------------------------------- #
@transaction.atomic
def user_register(
    *,
    email: str,
    password: str,
    first_name: str = "",
    last_name: str = "",
    phone: str = "",
) -> User:
    """Register a new user and dispatch a verification email.

    The account is created as ``is_active=True`` and
    ``is_email_verified=False``. The user can log in immediately but will
    be blocked from actions that require a verified email until they
    click the link from their inbox.

    Args:
        email: Unique email used as login.
        password: Plain-text password; hashed on write.
        first_name: Optional first name.
        last_name: Optional last name.
        phone: Optional phone number.

    Returns:
        The newly created :class:`User`.

    Raises:
        ConflictError: If a user with this email already exists.
        ValidationError: If the password fails Django validators.
    """
    if user_get_by_email(email=email) is not None:
        raise ConflictError(
            "A user with this email already exists.",
            code="EMAIL_ALREADY_REGISTERED",
            details={"email": email},
        )

    try:
        validate_password(password)
    except DjangoValidationError as exc:
        raise ValidationError(
            "Password does not meet requirements.",
            code="WEAK_PASSWORD",
            details={"errors": list(exc.messages)},
        ) from exc

    user = User.objects.create_user(
        email=email,
        password=password,
        first_name=first_name,
        last_name=last_name,
        phone=phone,
    )

    _issue_and_send_verification(user=user)
    return user


def _issue_and_send_verification(*, user: User) -> EmailVerificationToken:
    """Create a fresh verification token and send it via Celery."""
    token = EmailVerificationToken.objects.create(
        user=user,
        token=generate_token(),
        expires_at=timezone.now() + EmailVerificationToken.DEFAULT_LIFETIME,
    )
    # Deferred — in tests Celery is eager so this runs synchronously.
    send_verification_email.delay(to_email=user.email, token=token.token)
    return token


# --------------------------------------------------------------------------- #
# Authentication
# --------------------------------------------------------------------------- #
def user_authenticate(*, email: str, password: str) -> User:
    """Authenticate a user by email + password.

    Returns:
        The authenticated :class:`User`.

    Raises:
        AuthenticationError: If credentials are invalid or the account is
            disabled.
    """
    user = authenticate(username=email, password=password)
    if user is None:
        raise AuthenticationError(
            "Invalid email or password.",
            code="INVALID_CREDENTIALS",
        )
    if not user.is_active:
        raise AuthenticationError(
            "This account is disabled.",
            code="ACCOUNT_DISABLED",
        )
    return user  # type: ignore[return-value]


# --------------------------------------------------------------------------- #
# Email verification
# --------------------------------------------------------------------------- #
@transaction.atomic
def email_verification_confirm(*, token_value: str) -> User:
    """Consume a verification token and mark the user's email as verified.

    Raises:
        NotFoundError: Token string does not exist.
        ValidationError: Token is expired or already used.
    """
    token = email_verification_token_get(token=token_value)
    if token is None:
        raise NotFoundError(
            "Verification token not found.",
            code="TOKEN_NOT_FOUND",
        )
    if not token.is_valid():
        raise ValidationError(
            "Verification token is invalid or expired.",
            code="TOKEN_INVALID",
        )

    user = token.user
    if not user.is_email_verified:
        user.is_email_verified = True
        user.save(update_fields=("is_email_verified", "updated_at"))

    token.mark_used()
    return user


@transaction.atomic
def email_verification_resend(*, user: User) -> EmailVerificationToken | None:
    """Send a fresh verification link to an already-registered user.

    No-ops if the user is already verified.
    """
    if user.is_email_verified:
        return None
    return _issue_and_send_verification(user=user)


# --------------------------------------------------------------------------- #
# Password reset
# --------------------------------------------------------------------------- #
@transaction.atomic
def password_reset_request(*, email: str) -> None:
    """Issue a password-reset token and email it.

    For privacy the function never signals whether an account exists.
    """
    user = user_get_by_email(email=email)
    if user is None or not user.is_active:
        return

    token = PasswordResetToken.objects.create(
        user=user,
        token=generate_token(),
        expires_at=timezone.now() + PasswordResetToken.DEFAULT_LIFETIME,
    )
    send_password_reset_email.delay(to_email=user.email, token=token.token)


@transaction.atomic
def password_reset_confirm(*, token_value: str, new_password: str) -> User:
    """Consume a reset token and set a new password.

    Raises:
        NotFoundError: Token does not exist.
        ValidationError: Token is invalid/expired or password fails validators.
    """
    token = password_reset_token_get(token=token_value)
    if token is None:
        raise NotFoundError("Reset token not found.", code="TOKEN_NOT_FOUND")
    if not token.is_valid():
        raise ValidationError(
            "Reset token is invalid or expired.",
            code="TOKEN_INVALID",
        )

    user = token.user
    try:
        validate_password(new_password, user=user)
    except DjangoValidationError as exc:
        raise ValidationError(
            "Password does not meet requirements.",
            code="WEAK_PASSWORD",
            details={"errors": list(exc.messages)},
        ) from exc

    user.set_password(new_password)
    user.save(update_fields=("password", "updated_at"))
    token.mark_used()
    return user


# --------------------------------------------------------------------------- #
# Profile
# --------------------------------------------------------------------------- #
ALLOWED_PROFILE_FIELDS = frozenset({"first_name", "last_name", "phone", "birth_date"})


@transaction.atomic
def user_update_profile(*, user: User, data: dict[str, Any]) -> User:
    """Apply allowed profile changes to a user.

    Fields outside :data:`ALLOWED_PROFILE_FIELDS` are silently ignored —
    they should have been filtered at the serializer layer.
    """
    updated = []
    for field in ALLOWED_PROFILE_FIELDS & data.keys():
        setattr(user, field, data[field])
        updated.append(field)
    if updated:
        updated.append("updated_at")
        user.save(update_fields=updated)
    return user


@transaction.atomic
def user_change_password(
    *,
    user: User,
    current_password: str,
    new_password: str,
) -> User:
    """Verify current password and set a new one.

    Raises:
        AuthenticationError: Current password does not match.
        ValidationError: New password fails validators.
    """
    if not user.check_password(current_password):
        raise AuthenticationError(
            "Current password is incorrect.",
            code="INVALID_CREDENTIALS",
        )
    try:
        validate_password(new_password, user=user)
    except DjangoValidationError as exc:
        raise ValidationError(
            "Password does not meet requirements.",
            code="WEAK_PASSWORD",
            details={"errors": list(exc.messages)},
        ) from exc

    user.set_password(new_password)
    user.save(update_fields=("password", "updated_at"))
    return user
