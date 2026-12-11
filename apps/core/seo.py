import json

from django.contrib.sitemaps import Sitemap
from django.http import HttpResponse
from django.templatetags.static import static
from django.urls import reverse

from apps.catalogue.models import Product

from .models import Page


def share_picture(look) -> str:
    return static(f"img/share/{look}.jpg")


def robots(request):
    hidden = ("/ops/", "/admin/", "/basket/", "/checkout/", "/order/", "/find-order/")
    lines = ["User-agent: *"]
    lines += [f"Disallow: {prefix}{path}" for path in hidden for prefix in ("", "/bn")]
    lines.append(f"Sitemap: {request.build_absolute_uri('/sitemap.xml')}")
    return HttpResponse("\n".join(lines) + "\n", content_type="text/plain")


class _Shop(Sitemap):
    i18n = alternates = True


class Places(_Shop):
    def items(self):
        return ["home", "designs"]

    def location(self, item):
        return reverse(item)


class Cakes(_Shop):
    def items(self):
        return Product.objects.filter(is_active=True, variants__is_active=True).distinct()


class Pages(_Shop):
    def items(self):
        return Page.objects.filter(is_active=True)


SITEMAPS = {"places": Places, "cakes": Cakes, "pages": Pages}


def product_data(request, product) -> str:
    """What Google reads about a cake. Safe inside a script tag."""
    picture = product.photo.url if product.photo else share_picture(product.look)
    prices = [size.price for size in product.sizes]
    data = {
        "@context": "https://schema.org",
        "@type": "Product",
        "name": str(product),
        "description": product.description or str(product),
        "image": request.build_absolute_uri(picture),
        "brand": {"@type": "Brand", "name": "Pastry Station"},
        "offers": {
            "@type": "AggregateOffer",
            "priceCurrency": "BDT",
            "lowPrice": str(min(prices)),
            "highPrice": str(max(prices)),
            "offerCount": len(prices),
            "availability": "https://schema.org/InStock",
        },
    }
    return json.dumps(data).replace("<", "\\u003c")
