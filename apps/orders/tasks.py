from celery import shared_task

from . import photos, services


@shared_task
def send_reminders():
    services.send_reminders()


@shared_task
def sweep_photos():
    photos.sweep()
