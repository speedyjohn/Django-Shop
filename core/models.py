"""Abstract base models shared by all apps.

All domain models inherit from :class:`BaseModel` which provides a UUID
primary key and automatic ``created_at`` / ``updated_at`` timestamps.
"""

import uuid

from django.db import models


class BaseModel(models.Model):
    """Abstract base model with UUID id and timestamps.

    Attributes:
        id: UUIDv4 primary key, generated client-side.
        created_at: Timestamp of row creation (auto-set on first save).
        updated_at: Timestamp of last save (auto-updated on every save).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
        ordering = ("-created_at",)
