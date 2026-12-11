from celery import shared_task

from . import services


@shared_task
def deliver(pk):
    services.deliver_now(pk)


@shared_task
def retry_unsent():
    services.retry_unsent()
