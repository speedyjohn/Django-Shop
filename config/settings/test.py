"""Test settings.

Uses SQLite by default for speed, eager Celery, disables throttling.
Override DATABASE_URL via env if you want to test against PostgreSQL.
"""

from config.settings.base import *

DEBUG = False
SECRET_KEY = "test-secret-key"

# Fast DB for tests unless overridden
DATABASES = {
    "default": env.db(
        "DATABASE_URL",
        default="sqlite:///:memory:",
    ),
}

# Eager Celery (synchronous execution)
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True

# In-memory cache
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
    },
}

# In-memory email
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"

# Disable throttling in tests
REST_FRAMEWORK["DEFAULT_THROTTLE_CLASSES"] = ()
REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"] = {}

# Faster password hashing
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]

# Media in a temp folder
MEDIA_ROOT = BASE_DIR / ".test-media"
