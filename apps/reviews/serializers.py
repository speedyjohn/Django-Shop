"""DTO serializers for the reviews app."""

from __future__ import annotations

from rest_framework import serializers

from apps.reviews.models import Review


# --------------------------------------------------------------------------- #
# Inline author summary
# --------------------------------------------------------------------------- #
class _ReviewAuthorSerializer(serializers.Serializer[dict]):
    id = serializers.UUIDField(read_only=True)
    email = serializers.EmailField(read_only=True)
    first_name = serializers.CharField(read_only=True)
    last_name = serializers.CharField(read_only=True)


# --------------------------------------------------------------------------- #
# Output
# --------------------------------------------------------------------------- #
class ReviewOutputSerializer(serializers.ModelSerializer[Review]):
    user = _ReviewAuthorSerializer(read_only=True)

    class Meta:
        model = Review
        fields = ("id", "product", "user", "rating", "text", "created_at", "updated_at")
        read_only_fields = fields


# --------------------------------------------------------------------------- #
# Input
# --------------------------------------------------------------------------- #
class ReviewCreateInputSerializer(serializers.Serializer[dict]):
    rating = serializers.IntegerField(min_value=1, max_value=5)
    text = serializers.CharField(required=False, allow_blank=True)


class ReviewUpdateInputSerializer(serializers.Serializer[dict]):
    rating = serializers.IntegerField(min_value=1, max_value=5, required=False)
    text = serializers.CharField(required=False, allow_blank=True)
