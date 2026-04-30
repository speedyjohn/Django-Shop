"""Serializers for the users app.

Per HackSoft conventions, serializers are DTOs: they validate shape and
types only. They must never call ``save()`` or talk to the ORM. All
business decisions live in :mod:`apps.users.services`.
"""

from __future__ import annotations

from rest_framework import serializers

from apps.users.models import User


# --------------------------------------------------------------------------- #
# Input serializers (request bodies)
# --------------------------------------------------------------------------- #
class UserRegisterInputSerializer(serializers.Serializer[dict]):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=8, max_length=128)
    first_name = serializers.CharField(required=False, allow_blank=True, max_length=150)
    last_name = serializers.CharField(required=False, allow_blank=True, max_length=150)
    phone = serializers.CharField(required=False, allow_blank=True, max_length=32)


class UserLoginInputSerializer(serializers.Serializer[dict]):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)


class EmailVerificationInputSerializer(serializers.Serializer[dict]):
    token = serializers.CharField(max_length=256)


class PasswordResetRequestInputSerializer(serializers.Serializer[dict]):
    email = serializers.EmailField()


class PasswordResetConfirmInputSerializer(serializers.Serializer[dict]):
    token = serializers.CharField(max_length=256)
    new_password = serializers.CharField(write_only=True, min_length=8, max_length=128)


class ProfileUpdateInputSerializer(serializers.Serializer[dict]):
    first_name = serializers.CharField(required=False, allow_blank=True, max_length=150)
    last_name = serializers.CharField(required=False, allow_blank=True, max_length=150)
    phone = serializers.CharField(required=False, allow_blank=True, max_length=32)
    birth_date = serializers.DateField(required=False, allow_null=True)


class ChangePasswordInputSerializer(serializers.Serializer[dict]):
    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, min_length=8, max_length=128)


# --------------------------------------------------------------------------- #
# Output serializers (response bodies)
# --------------------------------------------------------------------------- #
class UserOutputSerializer(serializers.ModelSerializer[User]):
    class Meta:
        model = User
        fields = (
            "id",
            "email",
            "first_name",
            "last_name",
            "phone",
            "birth_date",
            "is_email_verified",
            "is_active",
            "is_staff",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class TokenPairOutputSerializer(serializers.Serializer[dict]):
    """Shape for the login / refresh responses."""

    access = serializers.CharField()
    refresh = serializers.CharField(required=False)
