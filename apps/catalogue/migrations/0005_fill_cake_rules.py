import re

from django.db import migrations


def fill(apps, schema_editor):
    Variant = apps.get_model("catalogue", "Variant")
    for variant in Variant.objects.filter(pounds=None, is_slice=False):
        if found := re.match(r"(\d+(?:\.\d)?) lb", variant.name_en or variant.name):
            variant.pounds = found[1]
            variant.save(update_fields=["pounds"])
    # Two tiers need a bigger cake and another day.
    apps.get_model("catalogue", "Design").objects.filter(decoration="tiered").update(
        min_pounds=2, extra_hours=24
    )


class Migration(migrations.Migration):
    dependencies = [("catalogue", "0004_cake_rules")]
    operations = [migrations.RunPython(fill, migrations.RunPython.noop)]
