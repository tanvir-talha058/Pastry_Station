from django.db import connection
from django.db.utils import OperationalError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.generic import TemplateView

from apps.catalogue.models import Design
from apps.catalogue.selectors import designs_on_cakes, products_on_sale
from apps.catalogue.views import for_preview
from apps.orders.selectors import best_seller, reviews_of

from .models import Page, PickupPoint
from .selectors import active_cities
from .settings_service import get_setting


class HomeView(TemplateView):
    template_name = "core/home.html"

    def get_context_data(self, **kwargs):
        products = list(products_on_sale())
        designs = designs_on_cakes(products)
        first = next(
            (p for p in products if p.look == "strawberry"), products[0] if products else None
        )
        cities = active_cities()
        used = {design.occasion for design in designs}
        return super().get_context_data(
            cities=cities,
            place_names=", ".join(city.name for city in cities),
            first=first,
            popular=best_seller(),
            products=products,
            designs=designs[:5],
            kitchen={
                "cakes": {
                    p.look: {"url": p.get_absolute_url(), "price": float(p.sizes[0].price)}
                    for p in products
                },
                "designs": [for_preview(design) for design in designs if design.decoration],
            },
            occasions=[choice for choice in Design.Occasion if choice in used],
            pickups=PickupPoint.objects.filter(is_active=True, hub__is_active=True),
            notice=get_setting("default_lead_time_hours", 24),
            reviews=reviews_of(),
            **kwargs,
        )


def page(request, slug):
    found = get_object_or_404(Page, slug=slug, is_active=True)
    return render(request, "core/page.html", {"page": found})


def healthz(request):
    try:
        connection.ensure_connection()
    except OperationalError:
        return JsonResponse({"status": "error", "db": "down"}, status=503)
    return JsonResponse({"status": "ok", "db": "ok"})
