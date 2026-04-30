"""Reusable DRF permissions."""

from __future__ import annotations

from typing import Any

from rest_framework import permissions
from rest_framework.request import Request
from rest_framework.views import APIView


class IsOwner(permissions.BasePermission):
    """Allow access only to the owner of the object.

    The object must expose a ``user`` attribute or be a ``User`` instance
    itself. Subclass and override ``owner_field`` to use a different attribute.
    """

    owner_field: str = "user"

    def has_object_permission(self, request: Request, view: APIView, obj: Any) -> bool:
        if obj is None:
            return False
        if hasattr(obj, self.owner_field):
            return getattr(obj, self.owner_field) == request.user
        return obj == request.user


class IsAdminOrReadOnly(permissions.BasePermission):
    """Allow unsafe methods only to staff users; safe methods are public."""

    def has_permission(self, request: Request, view: APIView) -> bool:
        if request.method in permissions.SAFE_METHODS:
            return True
        return bool(request.user and request.user.is_authenticated and request.user.is_staff)


class IsAdmin(permissions.BasePermission):
    """Allow access only to staff users."""

    def has_permission(self, request: Request, view: APIView) -> bool:
        return bool(request.user and request.user.is_authenticated and request.user.is_staff)


class IsAuthenticatedAndEmailVerified(permissions.BasePermission):
    """Allow only users who are authenticated and have confirmed their email.

    Used for actions that must not be performed by unverified accounts
    (for example creating orders).
    """

    message = "Email must be verified to perform this action."

    def has_permission(self, request: Request, view: APIView) -> bool:
        user = request.user
        if not (user and user.is_authenticated):
            return False
        return bool(getattr(user, "is_email_verified", False))
