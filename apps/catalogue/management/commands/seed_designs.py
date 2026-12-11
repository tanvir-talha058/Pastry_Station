from django.core.management.base import BaseCommand

from apps.catalogue.seed import seed_designs


class Command(BaseCommand):
    help = "Add the starter designs to the design library."

    def handle(self, *args, **options):
        self.stdout.write(f"Design: {seed_designs()} created")
