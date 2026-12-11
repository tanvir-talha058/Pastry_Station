from decimal import Decimal

from django.db import transaction

from apps.accounts.roles import ensure_role_groups

from .models import City, Hub, PickupPoint, SiteSetting, Zone

# Placeholder until the founder sets real fees; edited in the admin.
PLACEHOLDER_FEE = Decimal("100.00")

CITIES = [
    {
        "slug": "dhaka",
        "en": "Dhaka",
        "bn": "ঢাকা",
        "zones": [
            ("Gulshan", "গুলশান"),
            ("Dhanmondi", "ধানমন্ডি"),
            ("Mirpur", "মিরপুর"),
            ("Uttara", "উত্তরা"),
        ],
    },
    {
        "slug": "tangail",
        "en": "Tangail",
        "bn": "টাঙ্গাইল",
        "zones": [("Tangail Sadar", "টাঙ্গাইল সদর")],
    },
]

SETTINGS = {
    "slot_hold_minutes": (15, "Minutes an unpaid order keeps its delivery slot"),
    "default_lead_time_hours": (24, "Hours of notice a product needs unless it sets its own"),
    "default_slot_capacity": (10, "Orders per hub and slot unless the slot sets its own"),
    "default_advance_percent": (50, "Share of the total paid in advance, in percent"),
    "cod_enabled": (False, "Offer cash on delivery"),
    "otp_ttl_seconds": (300, "Seconds a login code stays valid"),
    "otp_max_attempts": (5, "Wrong guesses allowed per login code"),
    "otp_requests_per_10min": (3, "Login codes a number may request in 10 minutes"),
}


@transaction.atomic
def seed_reference_data() -> dict[str, int]:
    """Create missing reference rows. Existing rows are never changed."""
    created = {model.__name__: 0 for model in (City, Hub, Zone, PickupPoint, SiteSetting)}

    def ensure(model, defaults, **lookup):
        row, is_new = model.objects.get_or_create(**lookup, defaults=defaults)
        created[model.__name__] += is_new
        return row

    for data in CITIES:
        en, bn = data["en"], data["bn"]
        city = ensure(City, {"name_en": en, "name_bn": bn}, slug=data["slug"])
        hub = ensure(
            Hub,
            {"city": city, "name_en": f"{en} Hub", "name_bn": f"{bn} হাব"},
            slug=f"{data['slug']}-hub",
        )
        for zone_en, zone_bn in data["zones"]:
            ensure(
                Zone,
                {"hub": hub, "name_bn": zone_bn, "delivery_fee": PLACEHOLDER_FEE},
                city=city,
                name_en=zone_en,
            )
        ensure(
            PickupPoint,
            {"hub": hub, "name_bn": f"{bn} আউটলেট"},
            city=city,
            name_en=f"{en} Outlet",
        )

    for key, (value, description) in SETTINGS.items():
        ensure(SiteSetting, {"value": value, "description": description}, key=key)

    ensure_role_groups()
    return created
