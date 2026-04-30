"""Development settings.

Enables DEBUG, relaxes security, and adds debug toolbar.
"""

from config.settings.base import *

DEBUG = True

SECRET_KEY = env("SECRET_KEY", default="dev-secret-not-for-production")
ALLOWED_HOSTS = ["*"]

# Console email by default in dev
EMAIL_BACKEND = env(
    "EMAIL_BACKEND",
    default="django.core.mail.backends.console.EmailBackend",
)

# Show tracebacks in tests/dev errors
REST_FRAMEWORK["EXCEPTION_HANDLER"] = "core.exception_handler.custom_exception_handler"
