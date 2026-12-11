# Pastry Station

Online cake sales, assisted orders, production and delivery for Dhaka and Tangail.
The design is in `docs/superpowers/specs/`, and the sprint plans are in `docs/superpowers/plans/`.

## Set up

You need [uv](https://docs.astral.sh/uv/) and Docker Desktop. Without Docker, any local PostgreSQL
(16 or newer) works: set `DATABASE_URL` in `.env`. Redis is only needed to run Celery workers.

```
docker compose up -d
cp .env.example .env            # then set SECRET_KEY
uv sync
uv run python manage.py migrate
uv run python manage.py seed_reference_data
uv run python manage.py createsuperuser
uv run python manage.py enrol_totp 01XXXXXXXXX
uv run python manage.py tailwind runserver
```

`createsuperuser` asks for a mobile number and a name. `/admin/` also needs a code from an
authenticator app, so run `enrol_totp` with that number and scan the code it prints. Give other
staff their authenticator from the admin, under TOTP devices.

Open http://localhost:8000/ for English and http://localhost:8000/bn/ for Bangla.

## Everyday commands

```
uv run pytest                                   # needs PostgreSQL, never SQLite
uv run ruff check . && uv run ruff format .
uv run celery -A config worker -P solo -l info  # -P solo is required on Windows
uv run python manage.py tailwind build
uv run pybabel compile -d locale -D django      # after editing a .po file; commit the .mo
```

## Conventions

- Each app in `apps/` keeps writes and business rules in `services.py`, and reads scoped by user
  and location in `selectors.py`. Views stay thin and never write to models directly.
- Staff see only the hubs returned by `apps.accounts.selectors.scoped_hubs(user)`.
- Record sensitive actions with `apps.core.audit.log(...)`. Entries cannot be edited or deleted.
- Values the business may change are models or `SiteSetting` rows, read with `get_setting(key)`.
- Phone numbers are stored as `+8801XXXXXXXXX`. Use `normalize_bd_phone` on any input.
- Money is `Decimal` in BDT, never float.
