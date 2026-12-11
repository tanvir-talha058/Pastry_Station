from django.conf import settings
from django.conf.urls.i18n import i18n_patterns
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path
from django_otp.admin import OTPAdminSite

from apps.catalogue.views import designs, product
from apps.core.seo import SITEMAPS, robots
from apps.core.views import HomeView, healthz, page
from apps.orders import views as orders
from apps.payments import views as payments

# Every admin login needs an authenticator token as well as a password.
admin.site.__class__ = OTPAdminSite
admin.site.site_header = admin.site.site_title = "Pastry Station"
admin.site.index_title = "Run the shop"

urlpatterns = [
    path("healthz/", healthz, name="healthz"),
    path("admin/", admin.site.urls),
    path("robots.txt", robots, name="robots"),
    path("sitemap.xml", sitemap, {"sitemaps": SITEMAPS}, name="sitemap"),
    # Outside the prefix so SSLCommerz always has the same addresses.
    path("pay/back/", payments.back, name="pay-back"),
    path("pay/ipn/", payments.ipn, name="pay-ipn"),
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
    path("coupon/", orders.coupon, name="coupon"),
    path("find-order/", orders.find, name="find"),
    path("pages/<slug:slug>/", page, name="page"),
    path("order/<uuid:token>/pay/", payments.pay, name="pay"),
    path("order/<uuid:token>/review/", orders.review, name="review"),
    path("order/<uuid:token>/again/", orders.again, name="again"),
    path("checkout/", orders.checkout, name="checkout"),
    path("checkout/slots/", orders.slots, name="slots"),
    path("order/<uuid:token>/", orders.order, name="order"),
    path("ops/", include("apps.ops.urls")),
    prefix_default_language=False,
)
