from django.conf.urls.i18n import i18n_patterns
from django.contrib import admin
from django.urls import include, path
from django_otp.admin import OTPAdminSite

from apps.core.views import HomeView, healthz

# Every admin login needs an authenticator token as well as a password.
admin.site.__class__ = OTPAdminSite

urlpatterns = [
    path("healthz/", healthz, name="healthz"),
    path("admin/", admin.site.urls),
]

urlpatterns += i18n_patterns(
    # Inside the prefix so the page being left is resolved in its own language.
    path("i18n/", include("django.conf.urls.i18n")),
    path("", HomeView.as_view(), name="home"),
    prefix_default_language=False,
)
