from unittest import mock

from django.db import connection
from django.db.utils import OperationalError


def test_healthz_reports_db_ok(client, db):
    r = client.get("/healthz/")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "db": "ok"}


def test_healthz_reports_db_down(client):
    with mock.patch.object(connection, "ensure_connection", side_effect=OperationalError):
        r = client.get("/healthz/")
    assert r.status_code == 503
    assert r.json() == {"status": "error", "db": "down"}
