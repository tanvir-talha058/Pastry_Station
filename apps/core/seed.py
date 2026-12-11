from decimal import Decimal

from django.db import transaction
from django.utils.text import slugify

from apps.accounts.roles import ensure_role_groups

from .geography import DISTRICTS
from .models import City, Hub, Page, PickupPoint, SiteSetting, Zone

# Placeholder until the founder sets real fees; edited in the admin.
PLACEHOLDER_FEE = Decimal("100.00")

# Each zone: English name, Bangla name, latitude, longitude (roughly the middle of the area).
CITIES = [
    {
        "slug": "dhaka",
        "en": "Dhaka",
        "bn": "ঢাকা",
        "zones": [
            ("Gulshan", "গুলশান", "23.7925", "90.4078"),
            ("Dhanmondi", "ধানমন্ডি", "23.7461", "90.3742"),
            ("Mirpur", "মিরপুর", "23.8223", "90.3654"),
            ("Uttara", "উত্তরা", "23.8759", "90.3795"),
        ],
    },
    {
        "slug": "tangail",
        "en": "Tangail",
        "bn": "টাঙ্গাইল",
        "zones": [("Tangail Sadar", "টাঙ্গাইল সদর", "24.2513", "89.9167")],
    },
]

SETTINGS = {
    "slot_hold_minutes": (15, "Minutes an unpaid order keeps its delivery slot"),
    "default_lead_time_hours": (24, "Hours of notice a product needs unless it sets its own"),
    "default_slot_capacity": (10, "Orders per hub and slot unless the slot sets its own"),
    "default_advance_percent": (50, "Share of the total paid in advance, in percent"),
    "cod_enabled": (False, "Offer cash on delivery"),
    "phone_check_enabled": (False, "Text customers a code before they can order. Needs SMS"),
    "max_unconfirmed_orders": (3, "Orders one phone number may have waiting to be confirmed"),
    "max_orders_per_hour": (30, "Orders one internet connection may place in an hour"),
    "photo_cake_enabled": (True, "Let customers send a photo for their cake"),
    "photo_cake_price": (500, "Added to a cake when the customer sends a photo, in BDT"),
    "contact_phone": ("", "Shop phone number shown to customers"),
    "contact_whatsapp": ("", "WhatsApp number shown to customers"),
    "contact_address": ("", "Shop address shown to customers"),
    "contact_facebook": ("", "Address of the Facebook page, starting with https://"),
    "otp_ttl_seconds": (300, "Seconds a login code stays valid"),
    "otp_max_attempts": (5, "Wrong guesses allowed per login code"),
    "otp_requests_per_10min": (3, "Login codes a number may request in 10 minutes"),
}


PAGES = {
    "refunds": {
        "title_en": "Cancellations and refunds",
        "title_bn": "বাতিল ও ফেরত",
        "body_en": "DRAFT: check every line before showing this page.\n\n"
        "You can cancel free of charge until we start baking. Call us as soon as you can.\n\n"
        "Once baking has started, an advance payment cannot be returned.\n\n"
        "If your cake arrives damaged or wrong, send us a photo the same day. "
        "We will make a new one or return your money.",
        "body_bn": "খসড়া: পাতাটি দেখানোর আগে প্রতিটি লাইন যাচাই করুন।\n\n"
        "বেকিং শুরুর আগে পর্যন্ত বিনা খরচে বাতিল করতে পারেন। যত তাড়াতাড়ি পারেন ফোন করুন।\n\n"
        "বেকিং শুরু হলে অগ্রিম টাকা ফেরত দেওয়া যায় না।\n\n"
        "কেক নষ্ট বা ভুল হলে সেদিনই ছবি পাঠান। আমরা নতুন কেক দেব অথবা টাকা ফেরত দেব।",
    },
    "privacy": {
        "title_en": "Privacy",
        "title_bn": "গোপনীয়তা",
        "body_en": "DRAFT: check every line before showing this page.\n\n"
        "We keep your name, phone number, address, and any photo you send, so we can make and "
        "deliver your order.\n\nOnly our staff, the vendor making your cake, and the payment "
        "and SMS companies we use see what they need. We do not sell your details.\n\n"
        "To have your details removed, contact us.",
        "body_bn": "খসড়া: পাতাটি দেখানোর আগে প্রতিটি লাইন যাচাই করুন।\n\n"
        "অর্ডার তৈরি ও পৌঁছে দিতে আমরা আপনার নাম, ফোন নম্বর, ঠিকানা ও পাঠানো ছবি রাখি।\n\n"
        "আমাদের কর্মী, আপনার কেকের ভেন্ডর এবং পেমেন্ট ও এসএমএস কোম্পানি শুধু প্রয়োজনীয় "
        "তথ্য দেখে। আমরা আপনার তথ্য বিক্রি করি না।\n\nতথ্য মুছতে চাইলে যোগাযোগ করুন।",
    },
    "terms": {
        "title_en": "Terms",
        "title_bn": "শর্তাবলি",
        "body_en": "DRAFT: check every line before showing this page.\n\n"
        "An order is final once we confirm it.\n\n"
        "Cakes are made by hand, so yours may look a little different from the picture.\n\n"
        "Our kitchens use milk, eggs, wheat and nuts.",
        "body_bn": "খসড়া: পাতাটি দেখানোর আগে প্রতিটি লাইন যাচাই করুন।\n\n"
        "আমরা নিশ্চিত করলে অর্ডার চূড়ান্ত হয়।\n\n"
        "কেক হাতে তৈরি, তাই ছবির চেয়ে একটু আলাদা হতে পারে।\n\n"
        "আমাদের রান্নাঘরে দুধ, ডিম, গম ও বাদাম ব্যবহার হয়।",
    },
}


@transaction.atomic
def seed_reference_data() -> dict[str, int]:
    """Create missing reference rows. Existing rows are never changed."""
    created = {model.__name__: 0 for model in (City, Hub, Zone, PickupPoint, SiteSetting, Page)}

    def ensure(model, defaults, **lookup):
        row, is_new = model.objects.get_or_create(**lookup, defaults=defaults)
        created[model.__name__] += is_new
        return row

    served = {data["slug"] for data in CITIES}
    for division, districts in DISTRICTS.items():
        for en, bn in districts:
            slug = slugify(en)
            ensure(
                City,
                {
                    "division": division,
                    "name_en": en,
                    "name_bn": bn,
                    "is_active": slug in served,
                },
                slug=slug,
            )

    for data in CITIES:
        en, bn = data["en"], data["bn"]
        city = City.objects.get(slug=data["slug"])
        hub = ensure(
            Hub,
            {"city": city, "name_en": f"{en} Hub", "name_bn": f"{bn} হাব"},
            slug=f"{data['slug']}-hub",
        )
        for zone_en, zone_bn, latitude, longitude in data["zones"]:
            ensure(
                Zone,
                {
                    "name_bn": zone_bn,
                    "delivery_fee": PLACEHOLDER_FEE,
                    "latitude": Decimal(latitude),
                    "longitude": Decimal(longitude),
                },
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

    for position, (slug, texts) in enumerate(PAGES.items()):
        # Hidden until the founder has checked them.
        ensure(Page, {**texts, "position": position, "is_active": False}, slug=slug)

    ensure_role_groups()
    return created
