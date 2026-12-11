from django.db import migrations

ROLES = [
    "super_admin",
    "manager",
    "customer_service",
    "production",
    "delivery_coordinator",
    "rider",
    "finance",
    "marketing",
]


def create_groups(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    for name in ROLES:
        Group.objects.get_or_create(name=name)


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0002_staff_scope"),
        ("auth", "0012_alter_user_first_name_max_length"),
    ]

    operations = [migrations.RunPython(create_groups, migrations.RunPython.noop)]
