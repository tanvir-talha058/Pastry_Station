import json
import logging
import re
import urllib.request

from django.conf import settings

logger = logging.getLogger(__name__)


class SmsError(Exception):
    pass


def _console(phone, text):
    logger.warning("SMS to %s: %s", phone, text)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect would carry the key in the request to somewhere else."""

    def redirect_request(self, *args, **kwargs):
        return None


def _http(phone, text):
    """Any provider that takes a JSON POST. The body is a template, see .env.example."""
    if not settings.SMS_HTTP_URL.startswith("https://"):
        raise SmsError("SMS_HTTP_URL must start with https://")
    values = {"{phone}": phone.lstrip("+"), "{text}": text}
    body = {
        key: values.get(value, value) for key, value in json.loads(settings.SMS_HTTP_BODY).items()
    }
    request = urllib.request.Request(
        settings.SMS_HTTP_URL,
        json.dumps(body).encode(),
        {"Content-Type": "application/json", "Accept": "application/json"},
    )
    try:
        with urllib.request.build_opener(_NoRedirect).open(request, timeout=10) as reply:
            said = reply.read(2000).decode(errors="replace")
    except OSError as error:
        raise SmsError(f"The SMS provider could not be reached: {error}") from error
    if settings.SMS_HTTP_SUCCESS and not re.search(settings.SMS_HTTP_SUCCESS, said):
        raise SmsError(f"The SMS provider said: {said[:200]}")


BACKENDS = {"console": _console, "http": _http}
