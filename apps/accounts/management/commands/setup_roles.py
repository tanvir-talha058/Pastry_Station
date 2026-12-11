from django.core.management.base import BaseCommand

from apps.accounts.roles import ensure_role_groups


class Command(BaseCommand):
    help = "Create any missing staff role groups."

    def handle(self, *args, **options):
        ensure_role_groups()
        self.stdout.write(self.style.SUCCESS("Role groups are in place."))
