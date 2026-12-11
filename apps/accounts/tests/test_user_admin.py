from django.urls import reverse

from apps.accounts.models import User


def test_admin_can_add_user(admin_client):
    url = reverse("admin:accounts_user_add")
    assert admin_client.get(url).status_code == 200
    r = admin_client.post(
        url,
        {
            "phone": "01812-345678",
            "name": "Staff",
            "usable_password": "true",
            "password1": "long-Pass-9137",
            "password2": "long-Pass-9137",
        },
    )
    assert r.status_code == 302, r.context["adminform"].errors
    assert User.objects.get(name="Staff").phone == "+8801812345678"
