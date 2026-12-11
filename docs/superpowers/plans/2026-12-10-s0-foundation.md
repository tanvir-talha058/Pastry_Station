# Sprint S0 — Foundation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A runnable, tested Django 5.2 skeleton for Pastry Station: phone-based custom user, location config (cities, hubs, zones, pickup points, settings), roles with location scoping, append-only audit log, admin MFA, bilingual base templates with Tailwind/HTMX/Alpine, Celery wiring, seed data, CI, and the founder sign-off pack (ERD, role matrix, wireframes).

**Architecture:** Django monolith. Apps live under `apps/` with plain app labels (`core`, `accounts`). All writes go through `services.py` and scoped reads through `selectors.py`. Settings are split per environment and read from env vars. Postgres and Redis run in Docker. Django runs on the host via `uv`.

**Tech Stack:** Python 3.13, Django 5.2 LTS, PostgreSQL 16, Redis 7, Celery 5, django-environ, django-modeltranslation, django-otp, django-tailwind-cli, django-htmx, HTMX 2, Alpine.js 3, pytest-django, factory_boy, ruff, uv, GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-10-pastry-station-design.md`

## Global Constraints

- Django `>=5.2,<5.3`; Python 3.13; PostgreSQL 16 for dev, test and CI (never SQLite).
- Money: `DecimalField(max_digits=12, decimal_places=2)`, BDT only, no floats.
- Phone numbers are stored normalized as `+8801XXXXXXXXX` (14 chars, operator digit 3–9).
- Languages: `en` (default, no URL prefix) and `bn` (`/bn/` prefix).
- Nothing city-, hub-, fee- or policy-specific is hard-coded; such values live in models or `SiteSetting`.
- Staff (`is_staff=True`) must pass TOTP MFA to use `/admin/`.
- Audit log and later financial and stock records are append-only: no update, no delete.
- No live payment or SMS credentials anywhere in the repo; `.env` is git-ignored.
- Apps: `apps/<name>/` with `models.py`, `services.py`, `selectors.py`, `admin.py`, `tests/`.
- Dev machine is Windows 11. Commands below use `uv run …`, which works in PowerShell and Git Bash.

## Review Focus

1. **Phone typed in odd formats**, e.g. `01712-345678`, `+880 1712 345678`, `8801712345678`, Bangla digits `০১৭১২৩৪৫৬৭৮`. All should normalize to the same number, and duplicates must be rejected after normalization. → Task 2 tests.
2. **Staff scoped to one hub seeing another city's data.** A Tangail-hub user must get no Dhaka hubs from `scoped_hubs()`. → Task 4 test.
3. **Zone or pickup point attached to a hub in a different city.** Must fail validation, not save silently. → Task 3 test.
4. **Re-running the seed command after an admin edited a fee.** It must not duplicate rows or overwrite the edit. → Task 8 test.
5. **Language switch on a deep page.** Switching to বাংলা keeps the path; `/bn/` serves `lang="bn"`. → Task 6 test.

---

## File Structure

```
pyproject.toml, uv.lock, .python-version, .env.example, .gitignore, docker-compose.yml, manage.py, README.md
config/  __init__.py (imports celery app) · celery.py · urls.py · wsgi.py · asgi.py
config/settings/  base.py · dev.py · test.py · prod.py
apps/__init__.py
apps/core/  models.py (City, Hub, Zone, PickupPoint, SiteSetting, AuditLog) · phone.py · audit.py · settings_service.py · seed.py · translation.py · admin.py · views.py · tasks.py · management/commands/seed_reference_data.py · tests/
apps/accounts/  models.py (User, UserManager, StaffScope) · roles.py · selectors.py · admin.py · management/commands/setup_roles.py · migrations/ · tests/
templates/  base.html · partials/_language_switcher.html · core/home.html
static/  vendor/htmx.min.js · vendor/alpine.min.js · css/source.css (Tailwind input)
conftest.py · .github/workflows/ci.yml
docs/architecture/erd.md · docs/architecture/role-matrix.md · docs/design/direction.md · docs/design/wireframes/
```

---

### Task 1: Project scaffold, settings, Docker services, health check

**Files:**
- Create: `pyproject.toml`, `.python-version` (`3.13`), `.gitignore`, `.env.example`, `docker-compose.yml`, `manage.py`, `config/**`, `apps/__init__.py`, `apps/core/{__init__,apps,views,urls}.py`, `conftest.py`, `apps/core/tests/test_health.py`, `README.md`

**Interfaces:**
- Produces: `DJANGO_SETTINGS_MODULE` values `config.settings.dev|test|prod`; URL name `healthz`; env vars `DATABASE_URL`, `REDIS_URL`, `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`.

- [ ] **Step 1: Git housekeeping.** On `main`, commit the BRD and `docs/` as the initial commit (`chore: add BRD and design docs`), then `git switch -c s0-foundation`.
- [ ] **Step 2: Start services.** `docker-compose.yml` defines `postgres:16` (db/user/password `pastry`, port 5432, named volume, healthcheck), `redis:7` (6379) and `axllent/mailpit` (1025/8025). Run `docker compose up -d` (or, without Docker, point `DATABASE_URL` at any local Postgres). Expected: three containers running and healthy.
- [ ] **Step 3: Dependencies.** `uv init --bare` then `uv add "django>=5.2,<5.3" "psycopg[binary]>=3.2" django-environ django-modeltranslation django-otp qrcode django-tailwind-cli django-htmx "celery[redis]>=5.4" gunicorn whitenoise`; `uv add --dev pytest pytest-django factory-boy ruff`. In `pyproject.toml`: `[tool.pytest.ini_options]` with `DJANGO_SETTINGS_MODULE = "config.settings.test"` and `python_files = ["test_*.py"]`; `[tool.ruff]` with `line-length = 100`, `target-version = "py313"`, lint `select = ["E","F","I","B","UP","DJ"]`.
- [ ] **Step 4: Write the failing test** `apps/core/tests/test_health.py`:

```python
def test_healthz_reports_db_ok(client, db):
    r = client.get("/healthz/")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "db": "ok"}
```

- [ ] **Step 5: Run** `uv run pytest apps/core/tests/test_health.py -v`. Expected: FAIL (no settings or URL).
- [ ] **Step 6: Implement settings and the health view.**
  - `base.py`: `environ.Env`, `INSTALLED_APPS` incl. `apps.core`, `TIME_ZONE="Asia/Dhaka"`, `USE_TZ=True`, `DATABASES={"default": env.db("DATABASE_URL")}`, whitenoise middleware, templates dir `templates/`, `STATICFILES_DIRS=[BASE_DIR/"static"]`, `MEDIA_ROOT=BASE_DIR/"media"`.
  - `dev.py`: `DEBUG=True`, SMTP email to mailpit `localhost:1025`.
  - `test.py`: `PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"]`, `CELERY_TASK_ALWAYS_EAGER=True`.
  - `prod.py`: `DEBUG=False`, HSTS, `SECURE_SSL_REDIRECT`, secure cookies, `SECURE_PROXY_SSL_HEADER`.
  - `healthz(request) -> JsonResponse` calls `connection.ensure_connection()`. It returns `{"status":"ok","db":"ok"}`, or 503 `{"status":"error","db":"down"}` on `OperationalError`.
  - Copy `.env.example` → `.env` with `DATABASE_URL=postgres://pastry:pastry@localhost:5432/pastry`, `REDIS_URL=redis://localhost:6379/0`.
- [ ] **Step 7: Run** the test. Expected: PASS. Also `uv run python manage.py check` → `System check identified no issues (0 silenced).`
- [ ] **Step 8: Commit** `feat: scaffold Django project with split settings and health check`.

> Do **not** run `migrate` in this task. The custom user model (Task 2) must exist before the first migration. The test DB is created by pytest from scratch each run, so Step 7 is unaffected.

---

### Task 2: Phone normalization and custom User

**Files:**
- Create: `apps/core/phone.py`, `apps/core/tests/test_phone.py`, `apps/accounts/{__init__,apps,models,admin}.py`, `apps/accounts/tests/test_user.py`
- Modify: `config/settings/base.py` (`AUTH_USER_MODEL = "accounts.User"`, add `apps.accounts`)

**Interfaces:**
- Produces: `normalize_bd_phone(raw: str) -> str` (raises `django.core.exceptions.ValidationError`).
- `accounts.User`: fields `phone` (unique, 14 chars), `name`, `email` (blank), `is_staff`, `is_active`, `date_joined`. `USERNAME_FIELD="phone"`, `REQUIRED_FIELDS=["name"]`.
- `User.objects.create_user(phone, name="", password=None, **extra)` and `create_superuser(phone, name, password)`.

- [ ] **Step 1: Write failing tests** in `test_phone.py`:

```python
import pytest
from django.core.exceptions import ValidationError
from apps.core.phone import normalize_bd_phone

@pytest.mark.parametrize("raw", ["01712345678", "+8801712345678", "8801712345678",
    "+880 1712-345678", " 01712 345 678 ", "০১৭১২৩৪৫৬৭৮"])
def test_normalizes_variants(raw):
    assert normalize_bd_phone(raw) == "+8801712345678"

@pytest.mark.parametrize("raw", ["0171234567", "01212345678", "021234567", "abc", "", "+1 2025550100"])
def test_rejects_invalid(raw):
    with pytest.raises(ValidationError):
        normalize_bd_phone(raw)
```

  And in `test_user.py`:
  - `test_create_user_normalizes_phone`: `create_user("01712-345678", name="A").phone == "+8801712345678"`.
  - `test_duplicate_phone_in_other_format_rejected`: a second `create_user("+880 1712345678")` raises `IntegrityError`.
  - `test_customer_has_unusable_password_by_default`.
  - `test_create_superuser_sets_flags`.
- [ ] **Step 2: Run** `uv run pytest apps/core/tests/test_phone.py apps/accounts -v`. Expected: FAIL (import errors).
- [ ] **Step 3: Implement `normalize_bd_phone`.** Translate Bangla digits `০–৯` → `0–9`, drop everything except digits, then match `^(?:88)?(01[3-9]\d{8})$` and return `"+88" + group(1)`. A raw value that had a `+` must have started with `+88`.
- [ ] **Step 4: Implement `User`/`UserManager`** (`AbstractBaseUser` + `PermissionsMixin`). The manager calls `normalize_bd_phone` and uses `set_unusable_password()` when no password is given. Register in admin with phone/name search.
- [ ] **Step 5: Run** `uv run python manage.py makemigrations accounts && uv run python manage.py migrate`, then the tests. Expected: PASS.
- [ ] **Step 6: Commit** `feat(accounts): phone-based custom user with BD phone normalization`.

---

### Task 3: Location config: City, Hub, Zone, PickupPoint, SiteSetting

**Files:**
- Create: `apps/core/models.py`, `apps/core/translation.py`, `apps/core/admin.py`, `apps/core/settings_service.py`, `apps/core/tests/{factories,test_locations,test_site_settings}.py`
- Modify: `config/settings/base.py` (`modeltranslation` before `django.contrib.admin`; `LANGUAGES=[("en","English"),("bn","বাংলা")]`, `MODELTRANSLATION_DEFAULT_LANGUAGE="en"`)

**Interfaces:**
- Models (all with `is_active=True` default and `created_at`/`updated_at`):
  - `City(name[translatable], slug unique)`
  - `Hub(city FK PROTECT related_name="hubs", name[translatable], slug unique, address)`
  - `Zone(city FK PROTECT, hub FK PROTECT, name[translatable], delivery_fee Decimal(12,2) ≥ 0)`, unique `(city, name)`
  - `PickupPoint(city FK PROTECT, hub FK PROTECT, name[translatable], address)`
  - `SiteSetting(key SlugField unique, value JSONField, description)`
- `get_setting(key: str, default: Any = None) -> Any` in `settings_service.py`. It reads through Django's cache (key `sitesetting:<key>`), and `SiteSetting.save()`/`delete()` invalidate that key.
- Factories `CityFactory`, `HubFactory`, `ZoneFactory`, `PickupPointFactory`; Zone/PickupPoint factories build the hub in the same city.

- [ ] **Step 1: Write failing tests.**
  - `test_locations.py`:
    - `test_zone_hub_must_be_in_same_city`: `zone.full_clean()` with a Tangail hub and Dhaka city raises `ValidationError` with key `hub`.
    - `test_pickup_point_hub_must_be_in_same_city`: the same check for pickup points.
    - `test_delivery_fee_cannot_be_negative`: `full_clean` raises.
    - `test_city_name_translations`: `name_bn` is returned under `translation.override("bn")`.
  - `test_site_settings.py`:
    - `test_get_setting_returns_value_and_default`
    - `test_get_setting_reflects_update`
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement.**
  - Models with `clean()` on Zone and PickupPoint enforcing `hub.city_id == city_id`.
  - `CheckConstraint(condition=Q(delivery_fee__gte=0))`.
  - Translation registration.
  - Admin with `list_filter=("city","is_active")`.
- [ ] **Step 4: Run** `makemigrations core && migrate`, then the tests. Expected: PASS.
- [ ] **Step 5: Commit** `feat(core): configurable cities, hubs, zones, pickup points and site settings`.

---

### Task 4: Roles and location scoping

**Files:**
- Create: `apps/accounts/roles.py`, `apps/accounts/selectors.py`, data migration `apps/accounts/migrations/000X_create_role_groups.py`, `apps/accounts/management/commands/setup_roles.py`, `apps/accounts/tests/test_roles_scope.py`
- Modify: `apps/accounts/models.py` (add `StaffScope`), `apps/accounts/admin.py`

**Interfaces:**
- `roles.py`:
  - `class Role(models.TextChoices)` with values `SUPER_ADMIN="super_admin"`, `MANAGER="manager"`, `CUSTOMER_SERVICE="customer_service"`, `PRODUCTION="production"`, `DELIVERY_COORDINATOR="delivery_coordinator"`, `RIDER="rider"`, `FINANCE="finance"`, `MARKETING="marketing"`.
  - `ensure_role_groups() -> None`: idempotent; one Group per role, named by value.
  - `user_has_role(user, role: Role) -> bool`.
- `StaffScope(user OneToOne related_name="scope", cities M2M City blank, hubs M2M Hub blank, all_locations bool default False)`.
- `selectors.scoped_hubs(user) -> QuerySet[Hub]`:
  - Superuser, or `scope.all_locations` → all active hubs.
  - Otherwise, active hubs in `scope.hubs` ∪ active hubs whose city is in `scope.cities`.
  - Not staff, or no scope → `Hub.objects.none()`.
- `selectors.scoped_cities(user) -> QuerySet[City]` follows the same rules.
- Per-role model permissions are attached by later sprints as their models arrive. S0 only creates the groups.

- [ ] **Step 1: Write failing tests:**
  - `test_role_groups_exist_after_migrate` (all 8 present)
  - `test_ensure_role_groups_idempotent`
  - `test_hub_scoped_user_sees_only_that_hub`
  - `test_tangail_city_scope_excludes_dhaka_hubs`
  - `test_superuser_sees_all_hubs`
  - `test_customer_sees_no_hubs`
  - `test_inactive_hubs_excluded`
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement** the roles, `StaffScope`, selectors, the data migration (re-implements group creation with `apps.get_model("auth","Group")`; it does not import `roles.py` models), the `setup_roles` command, and a `StaffScope` inline on the User admin.
- [ ] **Step 4: Run** `makemigrations accounts && migrate`, then the tests. Expected: PASS.
- [ ] **Step 5: Commit** `feat(accounts): role groups and location-scoped staff access`.

---

### Task 5: Append-only audit log

**Files:**
- Create: `apps/core/audit.py`, `apps/core/tests/test_audit.py`
- Modify: `apps/core/models.py` (add `AuditLog`), `apps/core/admin.py`

**Interfaces:**
- `AuditLog` fields:
  - `actor` FK User, null, SET_NULL
  - `action` CharField(64), indexed
  - `target_type` FK ContentType, null
  - `target_id` CharField(64), blank
  - `changes` JSONField, default dict
  - `reason` TextField, blank
  - `ip` GenericIPAddressField, null
  - `created_at` auto, indexed
- Append-only enforcement:
  - `save()` raises `PermissionError` when the row is not new (`not self._state.adding`).
  - `delete()` raises `PermissionError`.
  - Manager from `AuditLogQuerySet`, whose `update()` and `delete()` raise `PermissionError`.
- `audit.log(action: str, *, actor=None, target=None, changes: dict | None = None, reason: str = "", request=None) -> AuditLog` takes the IP from `request.META["REMOTE_ADDR"]` when a request is given.
- Admin is read-only: `has_add_permission`, `has_change_permission` and `has_delete_permission` all return `False`.

- [ ] **Step 1: Write failing tests:**
  - `test_log_records_actor_target_and_changes`
  - `test_updating_entry_raises`
  - `test_deleting_entry_raises`
  - `test_queryset_update_and_delete_raise`
  - `test_admin_has_no_delete_permission`
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `makemigrations core && migrate`, then the tests. Expected: PASS.
- [ ] **Step 5: Commit** `feat(core): append-only audit log`.

---

### Task 6: Bilingual base templates, Tailwind, HTMX, Alpine, home page

**Files:**
- Create: `templates/base.html`, `templates/partials/_language_switcher.html`, `templates/core/home.html`, `static/css/source.css`, `static/vendor/htmx.min.js` (2.0.x), `static/vendor/alpine.min.js` (3.14.x), `apps/core/tests/test_i18n.py`, `locale/bn/LC_MESSAGES/django.po`
- Modify: `config/urls.py` (site pages under `i18n_patterns(..., prefix_default_language=False)`; `path("i18n/", include("django.conf.urls.i18n"))`; healthz and admin outside the i18n patterns), `config/settings/base.py` (`LocaleMiddleware` after sessions; `django_htmx` app + `HtmxMiddleware`; `django_tailwind_cli`; `LOCALE_PATHS=[BASE_DIR/"locale"]`)

**Interfaces:**
- `base.html` blocks: `title`, `extra_head`, `content`, `extra_js`. Root element `<html lang="{{ LANGUAGE_CODE }}">`.
- URL name `home`.
- Font stack: Noto Sans Bengali for `bn` (Google Fonts) until Task 10 sets the final pairing.

- [ ] **Step 1: Write failing tests:**
  - `test_home_english_default`: GET `/` → 200, contains `lang="en"`.
  - `test_home_bangla_prefix`: GET `/bn/` → 200, contains `lang="bn"`.
  - `test_language_switch_keeps_path`: POST `/i18n/setlang/` with `language=bn`, `next=/` → 302 to `/bn/`.
  - `test_htmx_and_alpine_included`: response contains `vendor/htmx.min.js` and `vendor/alpine.min.js`.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement.**
  - Mobile-first shell: header with wordmark, language switcher and footer placeholder.
  - `HomeView(TemplateView)`.
  - Build Tailwind: `uv run python manage.py tailwind build`.
  - Run `uv run python manage.py makemessages -l bn`, translate the shell strings, then `compilemessages`.
- [ ] **Step 4: Run** the tests. Expected: PASS. Manual check: `uv run python manage.py tailwind runserver`, then open `/` and `/bn/` in a browser.
- [ ] **Step 5: Commit** `feat(core): bilingual base layout with Tailwind, HTMX and Alpine`.

---

### Task 7: Admin MFA (TOTP) and Celery wiring

**Files:**
- Create: `config/celery.py`, `apps/core/tasks.py`, `apps/accounts/tests/test_admin_mfa.py`, `apps/core/tests/test_celery.py`
- Modify: `config/__init__.py`, `config/urls.py`, `config/settings/base.py` (`django_otp`, `django_otp.plugins.otp_totp`, `django_otp.middleware.OTPMiddleware` after auth middleware; `CELERY_BROKER_URL=env("REDIS_URL")`, `CELERY_TIMEZONE="Asia/Dhaka"`)

**Interfaces:**
- `/admin/` uses `django_otp.admin.OTPAdminSite` (`admin.site.__class__ = OTPAdminSite` in `config/urls.py`). Login requires phone + password + TOTP token.
- The first super admin enrols with `manage.py enrol_totp <phone>`, which prints the provisioning URI and QR code and refuses if a confirmed device exists.
- Other staff enrol TOTP via the admin `TOTPDevice` page: the super admin creates the device and the staff member scans the QR.
- `apps.core.tasks.ping() -> str` returns `"pong"` (proves Celery wiring).

- [ ] **Step 1: Write failing tests:**
  - `test_admin_requires_verified_otp`: a staff user logged in with a password only, GET `/admin/` → redirect to the admin login.
  - `test_admin_access_with_verified_otp`: create a `TOTPDevice`, post login with `otp_device` and a valid token computed via `django_otp.oath.TOTP(device.bin_key)` → `/admin/` returns 200.
  - `test_ping_task_eager`: `ping.delay().get() == "pong"`.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement** the OTP admin site and middleware, the Celery app (`app.config_from_object("django.conf:settings", namespace="CELERY")`, `autodiscover_tasks()`), and `ping`.
- [ ] **Step 4: Run** `migrate` (adds the otp tables), then the tests. Expected: PASS. Manual check: `uv run celery -A config worker -P solo -l info` starts (`-P solo` is required on Windows).
- [ ] **Step 5: Commit** `feat: enforce TOTP MFA for admin and wire Celery`.

---

### Task 8: Reference seed data and new-city configuration test

**Files:**
- Create: `apps/core/seed.py`, `apps/core/management/commands/seed_reference_data.py`, `apps/core/tests/test_seed.py`

**Interfaces:**
- `seed.seed_reference_data() -> dict[str, int]` returns created counts per model. It uses `get_or_create` keyed by slug (or `(city, name)` for zones) and **never overwrites existing rows**.
- Seeded values:
  - **Cities:** `dhaka` (Dhaka / ঢাকা) and `tangail` (Tangail / টাঙ্গাইল), each with one hub: `dhaka-hub`, `tangail-hub`.
  - **Zones** (placeholder fee `100.00`): Dhaka has Gulshan, Dhanmondi, Mirpur and Uttara; Tangail has Tangail Sadar.
  - **Pickup points:** one per city, named `<City> Outlet`.
  - **SiteSettings:** `slot_hold_minutes=15`, `default_lead_time_hours=24`, `default_slot_capacity=10`, `default_advance_percent=50`, `cod_enabled=false`, `otp_ttl_seconds=300`, `otp_max_attempts=5`, `otp_requests_per_10min=3`.
  - Calls `ensure_role_groups()`.
- The catalogue seed (BRD reference prices) is added in S1, once the catalogue models exist.

- [ ] **Step 1: Write failing tests:**
  - `test_seed_creates_both_cities_with_hubs`
  - `test_seed_is_idempotent`: a second run returns all zeros, and row counts are unchanged.
  - `test_seed_does_not_overwrite_admin_edits`: set the Gulshan fee to `150.00`, reseed, and the fee is still `150.00`.
  - `test_new_city_is_pure_configuration` (U16): create a Chattogram city, hub, zone and pickup point via the ORM only. `scoped_cities(superuser)` includes it and `zone.full_clean()` passes.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement** the seed module and command (prints the counts).
- [ ] **Step 4: Run** the tests, then `uv run python manage.py seed_reference_data`. Expected: tests PASS; the command prints the counts.
- [ ] **Step 5: Commit** `feat(core): idempotent reference seed for Dhaka and Tangail`.

---

### Task 9: CI and developer README

**Files:**
- Create: `.github/workflows/ci.yml`
- Modify: `README.md`

**Interfaces:**
- CI runs on push and PR, on Ubuntu, with `postgres:16` and `redis:7` services and `astral-sh/setup-uv`. Steps:
  1. `uv sync --frozen`
  2. `uv run ruff check .`
  3. `uv run ruff format --check .`
  4. `uv run python manage.py makemigrations --check --dry-run`
  5. `uv run pytest -q`
- CI env: `DATABASE_URL`, `REDIS_URL`, `SECRET_KEY=ci`, `DJANGO_SETTINGS_MODULE=config.settings.test`.

- [ ] **Step 1:** Write `ci.yml` as above.
- [ ] **Step 2: Verify locally** with the same sequence. Expected: ruff clean, `No changes detected`, all tests pass.
- [ ] **Step 3: README.** Cover prerequisites (uv, Docker Desktop) and setup:
  - `docker compose up -d`
  - copy `.env.example` to `.env`
  - `migrate`, `seed_reference_data`, `createsuperuser`
  - TOTP enrolment
  - `tailwind runserver`
  - Celery with `-P solo`

  Also describe the app conventions (services/selectors).
- [ ] **Step 4: Commit** `ci: lint, migration check and tests on Postgres`. The workflow only runs once a GitHub remote is added. Tanvir picks the repo owner, which should be business-owned per the BRD.

---

### Task 10: Founder sign-off pack: ERD, role matrix, design direction and wireframes

**Files:**
- Create: `docs/architecture/erd.md`, `docs/architecture/role-matrix.md`, `docs/design/direction.md`, `docs/design/wireframes/*.html`
- Modify: `templates/base.html` (final fonts)

**Interfaces:**
- Consumes: spec §5.2 and §6 (all apps and entities, including Phase 3/4), and the BRD role table and "Required data entities" list.

- [ ] **Step 1: ERD.** Write a Mermaid `erDiagram` covering every BRD entity, grouped by app per spec §5.2.
  - S0 models must match Tasks 2–5 exactly. Mark future entities as *planned*.
  - Include the BRD "Core relational model" cardinalities and the Zone/PickupPoint → Hub routing.
- [ ] **Step 2: Role matrix.** Rows are the 8 staff roles plus customer. Columns are catalogue, orders, quotations, payments, refunds, production/QC, delivery, complaints, inventory, finance, CRM/campaigns, configuration, reports, capacity override.
  - Cell values: `full / scoped / own / view / request / —`.
  - Note the location scoping, that CS can request refunds while Finance approves them, and that capacity override is for managers and super admin only.
- [ ] **Step 3: Design direction.** Invoke the `frontend-design:frontend-design` skill and write `direction.md`: palette tokens, Latin + Bangla type pairing, photography style, component tone, mobile-first rules.
- [ ] **Step 4: Wireframes.** Build static mobile-first HTML for home, catalogue, product/customizer, cart, checkout (incl. slot picker), order tracking, account, and the ops order queue.
  - Tailwind via CDN is allowed in these mockups only.
  - Publish them as an Artifact for the founder to review.
  - Update the `base.html` fonts to the chosen pairing.
- [ ] **Step 5: Commit** `docs: ERD, role matrix, design direction and wireframes for founder sign-off`.

**S0 exit:** all tests green and the ERD, role matrix and wireframes are ready to send to the founder. S1 feature work begins after founder sign-off.
