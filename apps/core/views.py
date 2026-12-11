from django.db import connection
from django.db.utils import OperationalError
from django.http import JsonResponse
from django.views.generic import TemplateView

from apps.catalogue.selectors import designs_on_cakes, products_on_sale

from .selectors import active_cities


class HomeView(TemplateView):
    template_name = "core/home.html"

    def get_context_data(self, **kwargs):
        products = list(products_on_sale())
        return super().get_context_data(
            cities=active_cities(),
            products=products,
            designs=designs_on_cakes(products)[:10],
            **kwargs,
        )


def healthz(request):
    try:
        connection.ensure_connection()
    except OperationalError:
        return JsonResponse({"status": "error", "db": "down"}, status=503)
    return JsonResponse({"status": "ok", "db": "ok"})
