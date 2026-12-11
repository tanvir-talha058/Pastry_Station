from django.core.management.base import BaseCommand

from apps.core.seed import seed_reference_data


class Command(BaseCommand):
    help = "Create missing cities, hubs, zones, pickup points, settings and role groups."

    def handle(self, *args, **options):
        for model, count in seed_reference_data().items():
            self.stdout.write(f"{model}: {count} created")
