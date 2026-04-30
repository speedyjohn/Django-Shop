"""URL configuration for API v1.

App URL modules are included here as they come online:
    - apps.users.urls        → /auth/, /users/
    - apps.catalog.urls      → /categories/, /products/, /admin/...
    - apps.cart.urls         → /cart/
    - apps.orders.urls       → /orders/, /admin/orders/
    - apps.reviews.urls      → /reviews/, /admin/reviews/
"""

from django.urls import include, path

urlpatterns = [
    path("", include("apps.users.urls")),
    path("", include("apps.catalog.urls")),
    path("", include("apps.cart.urls")),
    path("", include("apps.orders.urls")),
    path("", include("apps.reviews.urls")),
]
