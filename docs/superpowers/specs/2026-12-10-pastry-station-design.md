# Pastry Station — Design

Date: 2026-12-10 · Status: draft for Tanvir's approval · Source: `Pastry_Station_BRD .docx` (v1.0, 9 Dec 2026)

## 1. Intent

Pastry Station (a Coconut Station business) needs one platform that covers online cake sales, assisted orders (Facebook, WhatsApp, phone, outlet, corporate), production, delivery, finance and customer lifecycle. It launches in Dhaka and Tangail. Adding a new city, hub, zone or slot must be configuration only, never a code change.

This document is the **build roadmap** that Tanvir (development owner) and Claude will code from together in this repo. It is not the founder submission package (estimates, costs, sign-off), though it can feed one later.

## 2. Goals, non-goals, anti-goals

**Goals**
- Launchable platform after BRD Phases 1–2: mobile-first storefront, OTP checkout, payments, one shared order queue, production with QC, delivery and pickup, notifications, complaints and refunds, launch dashboard.
- Phase 3 (inventory, costing, finance) and Phase 4 (CRM, consent, campaigns, offers) built on the same codebase after launch.
- The full data model designed up front, so later phases add tables instead of reshaping existing ones.
- Every BRD acceptance gate and UAT item (U01–U16) backed by automated tests where it can be automated.

**Non-goals (for now)**
- Native mobile apps, loyalty points, referrals, franchise onboarding, third-party delivery integrations (BRD Phase 5).
- A public REST API. Business logic lives in services so an API can be added in Phase 5. Only the payment webhooks and a few HTMX endpoints are exposed.
- Founder-facing estimates and cost documents.

**Anti-goals (failures even if the feature "works")**
- Overbooking a slot, or charging a customer twice.
- Price changes that alter historical orders.
- Marking an order delivered without proof, or dispatching it before QC.
- Silently deleting financial or stock records (corrections are new entries).
- A customer seeing another customer's order or data.
- Hard-coding city, hub, price, fee or policy values.
- Messaging opted-out customers, or exposing occasion details without consent.

## 3. Constraints

- **Stack:** Django (Tanvir's decision). The BRD's stack is "a recommendation, not a mandate."
- **Founder decisions still pending:** payment gateway, SMS provider, final prices, delivery fees, advance/COD policy, refund policy, taxes, lead times, capacity, hubs, pickup points, own riders vs third party, hosting. All of these are **configuration or adapters**, with sandbox or console implementations until decided.
- **No live payment credentials in development.**
- **Pricing is not linear by weight:** each variant (product × weight) has its own price.
- **Bangla and English** content and UI.
- **Security baseline:** HTTPS, admin MFA, OTP expiry and rate limits, server-side object-level authorization, upload validation, audit logs, never store card data.
- **Development machine:** Windows 11. Docker is used for Postgres and Redis.

## 4. Approaches considered

| | Approach | Trade-off |
|---|---|---|
| **A (chosen)** | Django monolith: server-rendered templates + HTMX + Alpine.js + Tailwind. Business rules live in a service layer. | One codebase and one deploy, fastest to launch, good SEO. A rich app-like UI takes more effort. |
| B | Django REST API + separate Next.js frontend | Matches the BRD API contract and is app-ready, but two codebases and about twice the UI work before launch. |
| C | A plus customer-facing REST endpoints from day one | API-ready early, at roughly 20–30% more Phase 1 work for endpoints no client uses yet. |

**Tanvir picked A.** It suits a 12-week, two-person build, and because rules sit in services, adding the API in Phase 5 is cheap.

## 5. Architecture

### 5.1 Stack (Claude's calls unless noted)
- Python 3.13, **Django 5.2 LTS**, PostgreSQL 16, Redis 7, Celery + celery-beat.
- Frontend: Django templates, **HTMX**, **Alpine.js**, **Tailwind CSS** (`django-tailwind-cli`, standalone binary, no Node toolchain).
- Auth: a custom `User` model keyed on a unique, normalized BD mobile number (`+8801XXXXXXXXX`). Customers log in by OTP. Staff use password + **TOTP MFA** (`django-otp`), required for every staff role.
- Staff roles: super admin, manager, customer service, production, delivery coordinator, rider, finance, marketing. Customer service and manager are separate so that capacity override stays with managers; riders see only their assigned orders while coordinators assign them.
- Roles are Django Groups plus custom permissions, with **location scoping** (each staff user is assigned to cities and/or hubs, and querysets are filtered by it).
- Files: `django-storages`, S3-compatible in staging and production, local filesystem in development. Uploads are checked for type, size and pixel dimensions.
- i18n: Django translation for UI strings. Translatable model fields (product name and description, CMS pages, FAQs) use `django-modeltranslation` with `en` and `bn`.
- Money: `DecimalField(max_digits=12, decimal_places=2)`, BDT only. No floats.
- Tooling: `uv` for dependencies, `ruff` for linting and formatting, `pytest-django` + `factory_boy` for tests, `django-environ` for settings, `sentry-sdk` for error monitoring.
- Local development: Docker Compose runs Postgres, Redis and Mailpit. Django runs in a venv on the host for a fast dev loop. Staging and production run the full compose stack (web via gunicorn, worker, beat, Caddy/nginx).

### 5.2 Django apps

| App | Owns | BRD |
|---|---|---|
| `core` | City, Hub (outlet/production hub), Zone (area, delivery fee), PickupPoint, SiteSetting, AuditLog, money/phone utilities | P2-06, config |
| `accounts` | User, roles/permissions, location scope, OTP (request/verify, rate limits), Address, Occasion | P1-02, roles |
| `catalogue` | Category, Product, Variant (weight/size → price), ProductImage, CityAvailability, Allergen, CustomizationOption (shape, colour, topper, candles…) with price deltas, lead time | P1-01, P1-03 |
| `scheduling` | DeliverySlot template, SlotCapacity (hub × date × slot), BlackoutDate, SlotReservation (hold → confirmed → released/expired) | P1-11, P2-03 |
| `cart` | Cart, CartItem (session cart, merged into the user after OTP), server-side pricing | P1-04 |
| `orders` | Order, OrderItem (price and customization **snapshot**), OrderStatusHistory, status state machine, Quotation, assisted order entry | P2-01, P2-02, P1-03 |
| `offers` | Coupon (fixed/percent, validity, limits; basic in S2, eligibility and stacking rules in S7) | P1-04, P4-05 |
| `payments` | Payment, Refund, gateway adapter interface, webhook handling, idempotency keys, payment status derivation | P1-08 – P1-12 |
| `production` | ProductionTask, job sheet (print view), QualityCheck (mandatory checklist + final photo) | P2-04, P2-05 |
| `delivery` | Delivery, rider assignment, proof (photo/OTP/signature), COD collection, failed-delivery handling | P2-06, P2-07 |
| `notifications` | MessageTemplate (bn/en, editable), NotificationLog, SMS adapter, async sending | P2-08 |
| `support` | Complaint (category, owner, SLA, evidence, resolution), Review/feedback, refund/replacement link | P2-09, P2-10 |
| `content` | CMS pages (home blocks, about, contact, policies), FAQ | P1-07 |
| `dashboard` | Launch dashboard, CSV exports; later Phase 3/4 reports | P2-11, P3-08 |
| `inventory` *(Phase 3)* | Ingredient, Supplier, Purchase, Recipe (versioned), InventoryTransaction ledger | P3-01 – P3-05 |
| `finance` *(Phase 3)* | Expense, daily reconciliation (gateway / cash / rider COD), P&L reports | P3-06 – P3-08 |
| `crm` *(Phase 4)* | Customer 360 view, Segment, Consent + history, SuppressionList, Campaign, Recipient, attribution | P4-01 – P4-07 |

Code layout per app: `models.py`, `services.py` (all writes and business rules, transactional), `selectors.py` (read queries scoped by user and location), `views.py` (thin), `forms.py`, `tasks.py`, `templates/<app>/`, `tests/`. Views never write models directly.

### 5.3 Front-of-house surfaces
1. **Storefront** (`/`, `/bn/` prefixes): city picker, catalogue, product + customizer, cart, OTP checkout, payment, order tracking, account, content pages. Mobile-first.
2. **Operations portal** (`/ops/`): one custom portal with a role-aware nav. Includes the order queue and assisted order entry (CS), production queue and QC (production), rider view (rider, phone-optimised), finance views, complaints, and the dashboard.
3. **Django admin** (`/admin/`): super admin only, for configuration (cities, hubs, zones, slots, catalogue, templates, settings). Kept, not exposed to other roles.

Visual direction is set when the storefront is built (using the frontend-design skill): a warm bakery identity, bilingual typography that works well for Bangla script, photography-led product cards.

## 6. Key rules and flows

### 6.1 Pricing (server-side only)
`line = variant.price + Σ selected option deltas` × quantity. Then order-level coupon discount (Phase 4; Phase 1 supports admin-created fixed/percent coupons with no stacking), then delivery fee from the zone (or 0 for pickup). The total is recomputed in `checkout.quote()` and again at order creation. The client never sends prices. OrderItem stores the full snapshot (names, variant, options, unit price, deltas).

### 6.2 Slot capacity and reservation
- Capacity unit = **number of orders per hub × date × slot** (Claude's call; can be refined to weight units later without a schema break, since capacity is stored as an integer "units" field).
- A slot is bookable when it is not past the variant's lead time, is not a blackout date, the product is available in that city, and `confirmed + active holds < capacity`.
- Reservation runs inside `transaction.atomic()` with `select_for_update()` on the SlotCapacity row, creating a **hold** with a TTL (default 15 min, configurable).
- The hold becomes confirmed on successful payment, or immediately for COD or approved manual orders. A Celery beat task expires stale holds every minute.
- **Late payment** (callback after the hold expired): the order is moved to `on_hold` and flagged for review. If capacity still exists it is re-reserved; otherwise CS offers an alternative slot or a refund. Slots are never silently overbooked.
- Cancellation releases the reservation.
- **Hub routing** (Claude's call): every Zone and PickupPoint has a FK to exactly one Hub. The customer's zone or pickup point determines the hub before a slot is held. Staff may reassign an order to another hub (audited, re-reserves capacity at the new hub). A second hub in a city is pure configuration.
- **Staff override** (Tanvir's decision): users with `scheduling.override_capacity` (managers and super admin) can book past capacity or inside the lead time for assisted orders. The override needs a reason, writes an AuditLog entry, and the slot shows as over capacity. The storefront can never exceed capacity.

### 6.3 Order status machine
`received → pending_confirmation → confirmed → scheduled → in_preparation → quality_check → ready → (out_for_delivery | ready_for_pickup) → (delivered | picked_up) → completed`
Exceptions: `on_hold`, `cancelled`, `failed_delivery`, `returned`.
- Allowed transitions are defined in one table in `orders/services.py`. Each transition declares the permission it needs and any guards.
- Guards: `ready` requires a passed QC. `out_for_delivery` and `ready_for_pickup` are reachable only from `ready`. `delivered` and `picked_up` require proof (delivery photo/OTP/signature, or pickup handover confirmation). `completed` requires fulfilment **and** (paid in full **or** an approved receivable).
- Every transition writes OrderStatusHistory (actor, timestamp, from, to, reason).
- **Payment status is independent** of order status: `unpaid, pending, partial, paid, failed, refund_pending, partially_refunded, refunded`. It is derived from verified Payments and Refunds. Due = payable − verified net payments.

### 6.4 Payments
- `PaymentGateway` adapter interface: `initiate(order, amount) → redirect`, `verify_callback(request) → VerifiedResult`, `refund(payment, amount)`.
- Implementations: `FakeGateway` (development and tests, simulates success, failure and duplicate callbacks), **SSLCommerz sandbox** as the first real adapter (Claude's assumption: it covers card, bKash, Nagad, Rocket and upay through one integration, which is common in BD; swap it if the founder picks another), plus `cod` and `manual` (staff enter a reference and Finance verifies it).
- Webhook: verify signature or validation API, match transaction reference, amount and currency, and keep it **idempotent** via a unique `(gateway, gateway_txn_id)` constraint and a processed-event table. Duplicate callbacks are a no-op.
- Advance rule: configurable per product and city: `full`, `percent` (e.g. 50%), or `cod_allowed`. Checkout enforces the strictest rule across the cart.
- Refunds need Finance approval (CS can request, not approve). They store the gateway refund reference and flow into reconciliation.

### 6.5 OTP
6-digit code, hashed at rest, 5-minute expiry, max 5 verify attempts, request limit per phone and per IP (e.g. 3 per 10 minutes) using Redis. The SMS adapter has a console backend in development.

### 6.6 Quotations (complex designs)
Customer submits a reference image and notes → staff price it → the customer accepts via a link → a quoted order is created with the required advance → it then follows the normal payment and reservation flow.

### 6.7 Audit
`AuditLog` records sensitive actions: status changes, price and catalogue edits, refunds, payment verification, role changes, stock adjustments and exports. Financial and stock records are **append-only** (corrections are reversing entries). Normal staff cannot delete them; admin delete is disabled for those models.

## 7. Roadmap (sprints map to BRD phases)

Each sprint ends with a working demo locally (and on staging once it exists) and its tests passing.

| Sprint | BRD phase | Scope |
|---|---|---|
| **S0 — Foundation** (wk 1–2) | P0 | Repo scaffold, settings split (dev/test/staging/prod), Docker Compose (pg, redis, mailpit), custom User + phone utils, roles/Groups + location scope, `core` models (City, Hub, Zone, PickupPoint, SiteSetting), AuditLog, base templates + Tailwind/HTMX/Alpine, i18n wiring (bn/en), pytest + factories, ruff, CI (GitHub Actions), ERD generated from models, seed command for Dhaka/Tangail + reference catalogue. Storefront and ops wireframes / design direction. |
| **S1 — Catalogue & storefront** (wk 3–4) | P1 | `catalogue`, `content`; home, city picker, listing/search/filter, product page with customizer (HTMX price preview), content pages, bilingual. **Staging environment live by end of S1** (Docker Compose deploy + CI deploy job, account-agnostic so it moves to business-owned hosting by swapping credentials). |
| **S2 — Cart, slots, checkout, payments** (wk 5–6) | P1 | `cart`, `scheduling`, OTP auth, checkout (address/pickup, recipient, date/slot, policy acceptance), server quote, `orders` creation + snapshot, `payments` (Fake + SSLCommerz sandbox + COD + manual), webhook idempotency, hold expiry task, order tracking page + invoice, account pages, quotations, basic coupons (`offers`). |
| **S3 — Ops: orders & production** (wk 7) | P2 | `/ops/` portal shell + MFA, order queue, assisted order entry, status machine UI, production queue by hub/date, job sheet print view, QC checklist with photo. |
| **S4 — Delivery, notifications, support, launch** (wk 8) | P2 | `delivery` (rider portal, proof, COD), `notifications` (templates, SMS adapter, logs, Celery), `support` (complaints, SLA, refunds/replacements), launch dashboard + CSV, staging deployment, backups + restore test, launch-gate test run for both cities. **→ Launch.** |
| **S5 — Inventory & costing** (wk 9) | P3 | Ingredients, suppliers, purchases, versioned recipes, stock ledger (receipts, consumption on production, transfers, wastage, adjustments), product costing. |
| **S6 — Finance** (wk 10) | P3 | Expenses, daily reconciliation (gateway/cash/rider COD), reports: daily cash, sales, receivables, inventory valuation, profitability, monthly P&L. |
| **S7 — CRM core** (wk 11) | P4 | Customer 360, consent + history + suppression, configurable RFM segments, coupons/offers with stacking rules. |
| **S8 — Campaigns** (wk 12) | P4 | Campaigns (welcome, abandoned cart, occasion, winback…), scheduling, frequency caps, de-duplicated sends, attribution window, measurement with optional control group. |

Each sprint gets its own implementation plan (writing-plans) when it starts. The first plan covers S0 in detail.

**Founder sign-off (Tanvir's decision):** coding starts with S0 now. The S0 foundation doesn't depend on founder choices. S0 produces the ERD, role matrix and wireframes for founder sign-off before S1 feature work. No OpenAPI contract is produced, consistent with Approach A. If the founder insists on one, revisit Approach C.

**Timeline (Tanvir's decision):** launch at week 8 is a **target**, not a fixed date. Cut list agreed in advance, deferred to just after launch if S3–S4 slip: (1) quotation flow (complex designs taken by CS manually as assisted orders instead), (2) printable job-sheet view, (3) CSV exports, (4) the dashboard beyond orders-by-status and daily sales. The launch gate itself (BRD §6) is never cut.

## 7a. Non-functional requirements and handover (BRD p.10–11)

- **Performance:** key pages within 3 seconds; load test of catalogue and slot booking in S4. 99.9% uptime is a proposed target, measured after launch.
- **Privacy:** collect the minimum data; retention periods are `SiteSetting` values awaiting the founder; customers can request account deletion, which anonymises personal data but keeps financial records. Exports need a permission and are audited.
- **Reliability:** daily encrypted backups and a tested restore (S4, U15), error monitoring, retrying notification queue.
- **UAT evidence:** each U01–U16 run records expected result, actual result, evidence, tester, severity and sign-off. No open critical or high defects at launch.
- **Handover (S4, updated S8):** deployment guide, employee manual, integration setup, schema and backup, UAT and security report, monitoring and maintenance plan, secure credential transfer.

## 8. Testing

- TDD for services. Every BRD acceptance gate and UAT item has a named test where it can be automated:
  U01 OTP/access isolation · U02 catalogue/customization · U03 price calculation · U04 **concurrent slot booking** (real Postgres, threaded test) · U05 payment success/failure/duplicate callback · U06 assisted order · U07 QC enforcement · U08 delivery proof · U09 cancellation/refund · U10 cash reconciliation · U11 stock/costing · U12 consent · U13 dashboard reconciliation · U16 new-city configuration.
- U14 (mobile/accessibility) and U15 (backup restore) are manual or scripted checks with a recorded checklist.
- Tests run against PostgreSQL, not SQLite.

## 9. Founder decisions: defaults used until decided

| Decision | Default in code |
|---|---|
| Payment gateway | Fake + SSLCommerz sandbox adapter |
| SMS provider | Console backend; one real adapter added once chosen |
| Prices / catalogue | BRD reference prices seeded (Premium Coconut 1,000/1 lb, 130/slice; others 1,200/150) |
| Delivery fees, zones | Seeded placeholders, editable in admin |
| Advance / COD | 50% advance default, COD off; configurable per product/city |
| Lead time, capacity | 24 h lead time, 10 orders per hub per slot, 4 daily slots; editable |
| Hubs | One hub per city |
| Taxes | No tax line yet; the order model includes a `tax_amount` field set to 0 |
| Hosting | Docker Compose on a single VPS for staging/production |

## 10. Calls Claude made (for Tanvir to check)

Django 5.2 LTS + HTMX/Alpine/Tailwind; capacity counted in orders per hub-slot; hub routing via zone/pickup point; SSLCommerz sandbox as the first real gateway; 15-minute slot holds; OTP limits (5 min, 5 attempts, 3 per 10 min); staging by end of S1; Postgres for all tests; defaults in §9.

## 11. Left to the builder (Claude's calls during implementation)

Template/component structure, exact URL names, factory design, admin layouts, HTMX interaction details, and the exact visual design within the direction in §5.3.
