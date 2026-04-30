# Electronics Shop — Backend

Backend for an electronics online shop built with Django REST Framework,
following the [HackSoft Django styleguide][hacksoft] (services / selectors /
serializers / views).

**Status: ✅ complete. All 12 stages delivered.**

[hacksoft]: https://github.com/HackSoftware/Django-Styleguide

## Highlights

- **Python 3.12 / Django 5.1 / DRF 3.15**
- **PostgreSQL 16** (with GIN index on JSON product attributes), **Redis 7**, **Celery 5**
- **JWT** auth with refresh-token blacklist, **Argon2** password hashing
- Fully versioned REST API under `/api/v1/` + **OpenAPI / Swagger UI** at `/api/docs/`
- **321 tests / 94 % coverage**, all services 95 %+
- **Docker Compose** for local dev & production, multi-stage Dockerfile, Nginx in prod
- **Bulk product import** from CSV / XLSX — synchronous or Celery-backed
- Quality gates: `black`, `ruff`, `mypy --strict`, `pytest --cov`, `pre-commit`

## Project layout

```
electronics_shop/
├── config/                  # Django settings (base/dev/prod/test), urls, celery
├── core/                    # BaseModel, exceptions, exception_handler, pagination,
│                            # permissions, mixins, utils
├── apps/
│   ├── users/               # Custom User, JWT auth, email verification
│   ├── catalog/             # Category, Product (+ images, import)
│   ├── cart/                # Shopping cart
│   ├── orders/              # Order lifecycle with stock handling
│   └── reviews/             # Product reviews gated on completed purchase
├── api/v1/                  # Versioned URL aggregator
├── tests/                   # Cross-app tests (admin, core, permissions, etc.)
├── requirements/            # base.txt, development.txt, production.txt
├── docker/                  # Dockerfile, entrypoint.sh, nginx.conf
├── docker-compose.yml
├── pyproject.toml           # black / ruff / mypy / pytest config
├── .pre-commit-config.yaml
└── .env.example
```

Each app follows the same internal layout:

```
apps/<name>/
├── models.py           # Data + invariants
├── selectors.py        # Read-only queries
├── services.py         # Business logic (functions, @transaction.atomic)
├── serializers.py      # DTOs (no save(), no ORM)
├── views.py            # Thin HTTP layer
├── urls.py
├── admin.py
├── tasks.py            # Celery tasks (where applicable)
├── migrations/
└── tests/              # test_models, test_selectors, test_services, test_api
```

## Environment variables

All settings are read through `django-environ`. See `.env.example` for the full
template.

| Variable | Default | Description |
|---|---|---|
| `DJANGO_SETTINGS_MODULE` | `config.settings.development` | Which settings module to load |
| `DEBUG` | `False` | Django debug flag |
| `SECRET_KEY` | _(required in prod)_ | Django secret |
| `ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma-separated |
| `DATABASE_URL` | `postgres://shop:shop@db:5432/shop` | Postgres DSN |
| `REDIS_URL` | `redis://redis:6379/0` | Redis DSN for cache |
| `CELERY_BROKER_URL` | `redis://redis:6379/1` | Celery broker |
| `CELERY_RESULT_BACKEND` | `redis://redis:6379/2` | Celery results |
| `EMAIL_BACKEND` | console backend | SMTP in prod |
| `DEFAULT_FROM_EMAIL` | `noreply@electronics-shop.local` | Sender for outgoing email |
| `FRONTEND_URL` | `http://localhost:4200` | Used in verification / reset links |
| `CORS_ALLOWED_ORIGINS` | `http://localhost:4200` | Comma-separated |
| `JWT_ACCESS_LIFETIME_MINUTES` | `15` | Access token TTL |
| `JWT_REFRESH_LIFETIME_DAYS` | `7` | Refresh token TTL |
| `SENTRY_DSN` | _(empty)_ | Production error tracking |

## API reference

All endpoints live under `/api/v1/`. Authentication is JWT (`Authorization: Bearer <access_token>`).

### Authentication & profile (`/auth`, `/users`)

| Method | Path | Auth | Description |
|---|---|---|---|
| POST | `/auth/register/` | — | Register new user, send verification email |
| POST | `/auth/login/` | — | Return `{access, refresh}` |
| POST | `/auth/refresh/` | — | Rotate tokens; blacklists the old refresh |
| POST | `/auth/logout/` | bearer | Blacklist refresh token |
| POST | `/auth/verify-email/` | — | Confirm email via opaque token |
| POST | `/auth/password-reset/` | — | Send reset link (silent for unknown emails) |
| POST | `/auth/password-reset-confirm/` | — | Set new password |
| GET | `/users/me/` | bearer | Profile |
| PATCH | `/users/me/` | bearer | Update first/last/phone/birth_date |
| POST | `/users/me/change-password/` | bearer | Change password |

### Catalog (`/categories`, `/products`, `/admin/...`)

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/categories/` | — | All active categories |
| GET | `/categories/{slug}/` | — | Category detail |
| GET | `/products/` | — | Paginated list with filters: `category`, `price_min/max`, `search`, `in_stock`, `attributes__<key>`, `ordering` |
| GET | `/products/{slug}/` | — | Product detail + images |
| POST | `/admin/categories/` | staff | Create |
| PATCH | `/admin/categories/{id}/` | staff | Update |
| DELETE | `/admin/categories/{id}/` | staff | Soft delete (`is_active=False`) |
| GET | `/admin/products/` | staff | Full list incl. inactive |
| POST | `/admin/products/` | staff | Create |
| PATCH | `/admin/products/{id}/` | staff | Update |
| DELETE | `/admin/products/{id}/` | staff | Soft delete |
| POST | `/admin/products/import/` | staff | Bulk CSV / XLSX import (see below) |

### Cart (`/cart`)

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/cart/` | bearer | Current user's cart (lazy-created) |
| DELETE | `/cart/` | bearer | Clear all items |
| POST | `/cart/items/` | bearer | Add or increment `{product_id, quantity}` |
| PATCH | `/cart/items/{id}/` | bearer | Set absolute quantity |
| DELETE | `/cart/items/{id}/` | bearer | Remove line item |

### Orders (`/orders`, `/admin/orders`)

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/orders/` | bearer | Paginated list of own orders |
| POST | `/orders/` | bearer + **verified email** | Create from cart (atomic, with `SELECT FOR UPDATE`) |
| GET | `/orders/{id}/` | bearer | Detail |
| POST | `/orders/{id}/pay/` | bearer | Stub payment: `NEW → PAID` |
| POST | `/orders/{id}/cancel/` | bearer | `NEW/PAID → CANCELLED`, returns stock |
| GET | `/admin/orders/` | staff | All orders |
| GET | `/admin/orders/{id}/` | staff | Detail |
| PATCH | `/admin/orders/{id}/` | staff | Transition status (validates machine) |

**Order state machine:**

```
NEW ──(/pay/)──> PAID ──(admin)──> COMPLETED
  │                 │
  └──(/cancel/)────┴──> CANCELLED
```

### Reviews (`/products/{id}/reviews`, `/reviews`, `/admin/reviews`)

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/products/{product_id}/reviews/` | — | Paginated reviews for a product |
| POST | `/products/{product_id}/reviews/` | bearer + **completed purchase** | Create |
| PATCH | `/reviews/{id}/` | bearer (owner) | Update own |
| DELETE | `/reviews/{id}/` | bearer (owner) | Delete own |
| DELETE | `/admin/reviews/{id}/` | staff | Delete any review |

## Error envelope

All non-2xx responses share a single shape:

```json
{
  "error": {
    "code": "INSUFFICIENT_STOCK",
    "message": "Not enough stock for 'MacBook Pro'",
    "details": { "product_id": "...", "requested": 5, "available": 2 }
  }
}
```

Codes are machine-readable `UPPER_SNAKE_CASE` constants so an Angular client can
branch on them without parsing text. See `core/exceptions.py` for the canonical
list.

## Example requests

```bash
# Register
curl -X POST http://localhost:8000/api/v1/auth/register/ \
     -H 'Content-Type: application/json' \
     -d '{"email":"a@b.com","password":"Passw0rd!!","first_name":"Ann"}'

# Login → tokens
ACCESS=$(curl -sX POST http://localhost:8000/api/v1/auth/login/ \
     -H 'Content-Type: application/json' \
     -d '{"email":"a@b.com","password":"Passw0rd!!"}' | jq -r .access)

# Browse catalog
curl "http://localhost:8000/api/v1/products/?category=laptops&price_min=1000&ordering=-price"

# Add to cart
curl -X POST http://localhost:8000/api/v1/cart/items/ \
     -H "Authorization: Bearer $ACCESS" \
     -H 'Content-Type: application/json' \
     -d '{"product_id":"<uuid>","quantity":1}'

# Create order
curl -X POST http://localhost:8000/api/v1/orders/ \
     -H "Authorization: Bearer $ACCESS" \
     -H 'Content-Type: application/json' \
     -d '{"shipping_country":"US","shipping_city":"SF","shipping_street":"1 Market","shipping_postal_code":"94103","contact_phone":"+15550100"}'

# Bulk product import (admin only, CSV)
curl -X POST http://localhost:8000/api/v1/admin/products/import/ \
     -H "Authorization: Bearer $ADMIN_ACCESS" \
     -F file=@products.csv -F strict=false -F async_import=false
```

### CSV / Excel import format

```
name,category_slug,price,stock,description,attributes,main_image_url,slug,is_active
MacBook Pro,laptops,2499.00,10,Powerful laptop,"{""ram"":""16GB""}",,,true
```

Required columns: `name`, `category_slug`, `price`, `stock`.
Response (`strict=false`):

```json
{
  "created": 24,
  "errors": [
    { "row": 7, "error": "Unknown category_slug: 'phones-old'" },
    { "row": 12, "error": "Invalid price: 'NaN'" }
  ]
}
```

With `async_import=true`, returns `202 Accepted` with `{"task_id": "...", "status": "queued"}`.

## Architecture rules (HackSoft)

- Business logic lives in `services.py` (functions, not classes).
- Read-only queries live in `selectors.py`.
- Serializers are **DTOs** — no `save()`, no business logic.
- Views are thin: parse HTTP, call a service or selector, serialize, return.
- All services take keyword-only arguments: `def do_x(*, user, data): ...`
- `@transaction.atomic` belongs in services, never in views.
- Models hold data and invariants only.

## Development

```bash
# Format / lint / type-check
black .
ruff check --fix .
mypy .

# Tests
pytest                      # full suite
pytest apps/orders/tests/   # one app
pytest --cov                # with coverage

# Pre-commit
pre-commit install
pre-commit run --all-files
```

## Production notes

- `config/settings/production.py` enables HSTS, secure cookies, SSL redirect,
  `X-Frame-Options: DENY`, and optional Sentry.
- `docker-compose --profile production up` brings up Nginx + Gunicorn.
- `SECRET_KEY`, `ALLOWED_HOSTS`, `DATABASE_URL`, SMTP credentials and
  `SENTRY_DSN` must be set via the environment.
- Throttling defaults: 100 req/min for anonymous, 1000 req/min for
  authenticated — tune in `REST_FRAMEWORK['DEFAULT_THROTTLE_RATES']`.
- CORS is restricted to `CORS_ALLOWED_ORIGINS` (comma-separated list).
- Passwords use Argon2 first, with a PBKDF2 fallback for legacy hashes.

## Roadmap — all stages complete

1. ✅ Infrastructure (Docker, settings, structure)
2. ✅ Core layer (BaseModel, exceptions, handler, pagination, permissions)
3. ✅ `apps/users` — custom User, JWT auth, email verification
4. ✅ `apps/catalog` — categories, products, images
5. ✅ `apps/cart`
6. ✅ `apps/orders` — order lifecycle with stock handling
7. ✅ `apps/reviews` — reviews gated on completed purchase
8. ✅ Django Admin
9. ✅ CSV / Excel import
10. ✅ Security hardening + OpenAPI polish
11. ✅ Tests to 80 %+ coverage (delivered 94 %)
12. ✅ Finalization / docs
