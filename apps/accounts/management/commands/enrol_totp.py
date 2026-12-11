import io

import qrcode
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django_otp.plugins.otp_totp.models import TOTPDevice

from apps.accounts.models import User


class Command(BaseCommand):
    help = "Give a staff member their first authenticator. Needed once, for the first super admin."

    def add_arguments(self, parser):
        parser.add_argument("phone")

    @transaction.atomic
    def handle(self, *args, phone, **options):
        try:
            user = User.objects.get_by_natural_key(phone)
        except User.DoesNotExist:
            user = None
        if user is None or not user.is_staff:
            raise CommandError(f"No staff user has the number {phone}.")
        if TOTPDevice.objects.filter(user=user, confirmed=True).exists():
            raise CommandError(f"{user} already has an authenticator.")

        device = TOTPDevice.objects.create(user=user, name="Authenticator", confirmed=True)
        qr = qrcode.QRCode()
        qr.add_data(device.config_url)
        drawing = io.StringIO()
        qr.print_ascii(out=drawing)
        try:
            self.stdout.write(drawing.getvalue())
        except UnicodeEncodeError:
            pass  # This console cannot draw the code; the address below still works.
        self.stdout.write(f"Scan the code, or add this address by hand:\n{device.config_url}")
