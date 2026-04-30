"""Celery application for the project.

Loaded by ``config/__init__.py`` so that ``@shared_task`` decorators
across apps register properly.
"""

import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.development")

app = Celery("electronics_shop")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()


@app.task(bind=True, ignore_result=True)
def debug_task(self) -> None:
    """Simple debug task for verifying worker is alive."""
    print(f"Request: {self.request!r}")
