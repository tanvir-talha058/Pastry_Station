import re

import pytest

from apps.catalogue.seed import seed_catalogue
from apps.core.tests.factories import CityFactory

pytestmark = pytest.mark.django_db


def test_home_english_default(client):
    r = client.get("/", headers={"accept-language": "bn"})
    assert r.status_code == 200
    assert 'lang="en"' in r.text


def test_home_bangla_prefix(client):
    r = client.get("/bn/")
    assert r.status_code == 200
    assert '<html lang="bn"' in r.text
    assert "পেস্ট্রি স্টেশন" in r.text


@pytest.mark.parametrize(
    ("language", "current", "expected"),
    [("bn", "/", "/bn/"), ("en", "/bn/", "/"), ("bn", "/?city=dhaka", "/bn/?city=dhaka")],
)
def test_language_switch_keeps_path(client, language, current, expected):
    # Submit the switcher exactly as the rendered page would.
    action = re.search(r'<form action="([^"]+)"', client.get(current).text).group(1)
    r = client.post(action, {"language": language, "next": current})
    assert r.status_code == 302
    assert r.url == expected


def test_switcher_posts_current_path(client):
    assert 'name="next" value="/bn/?a=1"' in client.get("/bn/?a=1").text


def test_htmx_and_alpine_included(client):
    html = client.get("/").text
    assert "vendor/htmx.min.js" in html
    assert "vendor/alpine.min.js" in html


def test_home_lists_active_cities_in_current_language(client):
    CityFactory(name="Dhaka", name_bn="ঢাকা")
    CityFactory(name="Closedville", is_active=False)
    html = client.get("/bn/").text
    assert "ঢাকা" in html
    assert "Closedville" not in html


def test_home_shows_the_live_cake(client):
    seed_catalogue()
    html = client.get("/bn/").text
    assert "js/cake3d.js" in html
    assert "প্রিমিয়াম কোকোনাট" in html


def test_switcher_names_each_language_in_itself(client):
    assert ">English</button>" in client.get("/bn/").text
    assert ">বাংলা</button>" in client.get("/").text
