from decimal import Decimal

from django.db import migrations

COORDINATES = {
    "Gulshan": ("23.7925", "90.4078"),
    "Dhanmondi": ("23.7461", "90.3742"),
    "Mirpur": ("23.8223", "90.3654"),
    "Uttara": ("23.8759", "90.3795"),
    "Tangail Sadar": ("24.2513", "89.9167"),
}


def use_nearest_vendor(apps, schema_editor):
    """The seed used to tie every zone to its city's only hub. Free them to find the nearest."""
    Zone = apps.get_model("core", "Zone")
    Zone.objects.update(hub=None)
    for name, (latitude, longitude) in COORDINATES.items():
        Zone.objects.filter(name_en=name, latitude=None).update(
            latitude=Decimal(latitude), longitude=Decimal(longitude)
        )


class Migration(migrations.Migration):
    dependencies = [("core", "0003_vendor_location")]

    operations = [migrations.RunPython(use_nearest_vendor, migrations.RunPython.noop)]
