# Putting the shop online

You need a Linux server with 2 GB of memory and Docker, and a domain whose A record points at it.

```
git clone <this repository> shop && cd shop/deploy
cp .env.example .env && nano .env
docker compose up -d --build
docker compose exec web python manage.py seed_reference_data
docker compose exec web python manage.py seed_designs
docker compose exec web python manage.py createsuperuser
docker compose exec web python manage.py enrol_totp 01XXXXXXXXX
```

Caddy gets the HTTPS certificate by itself. To update: `git pull && docker compose up -d --build`.

## Backups

The `backup` service saves the database and photos to `deploy/backups/` every day and keeps two
weeks. **Copy that folder to another machine**: a copy on the same server is lost with the server.

To restore the database:

```
docker compose stop web worker beat
docker compose exec -T db pg_restore -U pastry -d pastry --clean --if-exists < backups/db-DATE.dump
docker compose start web worker beat
```

## Turning things on

| What | Where |
|---|---|
| Text messages | `SMS_*` in `deploy/.env` |
| Vendor's number for new orders | Admin, Vendors |
| Code check before ordering | Admin, Site settings, `phone_check_enabled` = `true` |
| Online payment | `SSLCOMMERZ_*` in `deploy/.env`. Test with the sandbox, then `SSLCOMMERZ_SANDBOX=False` |
| Advance to pay | Admin, Site settings, `default_advance_percent` |
| Contact details | Admin, Site settings, `contact_*` |
| Refund, privacy and terms pages | Admin, Pages. Check the drafts, then tick active |
| Photo cakes | Admin, Site settings, `photo_cake_*` |
| Discount codes, reviews | Admin |
