from django.conf import settings
from django.conf.urls.i18n import i18n_patterns
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from django_otp.admin import OTPAdminSite

from apps.catalogue.views import designs, product
from apps.core.views import HomeView, healthz
from apps.orders import views as orders

# Every admin login needs an authenticator token as well as a password.
admin.site.__class__ = OTPAdminSite
admin.site.site_header = admin.site.site_title = "Pastry Station"
admin.site.index_title = "Run the shop"

urlpatterns = [
    path("healthz/", healthz, name="healthz"),
    path("admin/", admin.site.urls),
]

# Development only: Django serves no uploads when DEBUG is off.
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

urlpatterns += i18n_patterns(
    # Inside the prefix so the page being left is resolved in its own language.
    path("i18n/", include("django.conf.urls.i18n")),
    path("", HomeView.as_view(), name="home"),
    path("cakes/<slug:slug>/", product, name="product"),
    path("designs/", designs, name="designs"),
    path("basket/", orders.basket, name="basket"),
    path("basket/<str:key>/", orders.basket_line, name="basket-line"),
    path("checkout/", orders.checkout, name="checkout"),
    path("checkout/slots/", orders.slots, name="slots"),
    path("order/<uuid:token>/", orders.order, name="order"),
    path("ops/", include("apps.ops.urls")),
    prefix_default_language=False,
)
