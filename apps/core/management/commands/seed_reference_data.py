from django.core.management.base import BaseCommand

from apps.catalogue.seed import seed_catalogue
from apps.core.seed import seed_reference_data


class Command(BaseCommand):
    help = "Create missing cities, hubs, zones, pickup points, settings, roles, cakes and slots."

    def handle(self, *args, **options):
        for model, count in (seed_reference_data() | seed_catalogue()).items():
            self.stdout.write(f"{model}: {count} created")
