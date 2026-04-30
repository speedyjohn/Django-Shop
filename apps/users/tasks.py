"""Celery tasks for the users app.

Tasks are small wrappers around :mod:`django.core.mail` kept in their own
module so :func:`app.autodiscover_tasks` can find them without importing
services (which would create a circular dependency at worker startup).
"""

from __future__ import annotations

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail


@shared_task(name="users.send_verification_email")
def send_verification_email(*, to_email: str, token: str) -> None:
    """Send an email containing the verification link.

    Args:
        to_email: Recipient address.
        token: Opaque verification token (not the DB row id).
    """
    verify_url = f"{settings.FRONTEND_URL}/verify-email?token={token}"
    send_mail(
        subject="Please verify your email",
        message=(
            "Welcome! Please verify your email address by visiting:\n\n"
            f"{verify_url}\n\nIf you did not sign up, ignore this message."
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[to_email],
        fail_silently=False,
    )


@shared_task(name="users.send_password_reset_email")
def send_password_reset_email(*, to_email: str, token: str) -> None:
    """Send an email with a password-reset link."""
    reset_url = f"{settings.FRONTEND_URL}/password-reset?token={token}"
    send_mail(
        subject="Password reset request",
        message=(
            "A password reset was requested for your account.\n\n"
            f"If this was you, visit: {reset_url}\n\n"
            "If you did not request a reset, you can safely ignore this email."
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[to_email],
        fail_silently=False,
    )
