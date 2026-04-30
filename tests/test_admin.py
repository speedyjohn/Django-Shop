"""Smoke tests that every registered admin changelist opens without errors.

Catches most broken readonly_fields / list_display / list_select_related
configurations without having to click through the UI.
"""

from __future__ import annotations

import pytest
from django.contrib import admin
from django.urls import reverse
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db


def _iter_registered_models():
    # Skip models Django/third-party register — only test our own.
    our_labels = {"users", "catalog", "cart", "orders", "reviews"}
    for model in admin.site._registry:
        if model._meta.app_label in our_labels:
            yield model


class TestAdminChangelists:
    @pytest.mark.parametrize(
        "model",
        list(_iter_registered_models()),
        ids=lambda m: m._meta.label,
    )
    def test_changelist_loads(self, staff_user, model) -> None:
        # Make staff superuser for admin access
        staff_user.is_superuser = True
        staff_user.save(update_fields=("is_superuser",))

        client = APIClient()
        client.force_login(staff_user)

        url = reverse(f"admin:{model._meta.app_label}_{model._meta.model_name}_changelist")
        response = client.get(url)
        assert (
            response.status_code == 200
        ), f"Changelist for {model._meta.label} returned {response.status_code}"

    def test_admin_index_loads(self, staff_user) -> None:
        staff_user.is_superuser = True
        staff_user.save(update_fields=("is_superuser",))
        client = APIClient()
        client.force_login(staff_user)
        response = client.get(reverse("admin:index"))
        assert response.status_code == 200
