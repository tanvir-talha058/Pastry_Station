"""SSLCommerz, which takes bKash, Nagad, Rocket and cards."""

import json
import urllib.parse
import urllib.request
from decimal import Decimal, InvalidOperation

from django.conf import settings


class GatewayError(Exception):
    pass


def _host() -> str:
    name = "sandbox" if settings.SSLCOMMERZ_SANDBOX else "securepay"
    return f"https://{name}.sslcommerz.com"


def _ask(url, data=None) -> dict:
    body = urllib.parse.urlencode(data).encode() if data else None
    try:
        with urllib.request.urlopen(url, body, timeout=15) as reply:
            said = json.load(reply)
    except (OSError, ValueError) as error:
        raise GatewayError(str(error)) from error
    if not isinstance(said, dict):
        raise GatewayError("The payment company sent an odd reply.")
    return said


def start(payment, back_url, ipn_url) -> str:
    """Open a payment and return the page to send the customer to."""
    order = payment.order
    said = _ask(
        f"{_host()}/gwprocess/v4/api.php",
        {
            "store_id": settings.SSLCOMMERZ_STORE_ID,
            "store_passwd": settings.SSLCOMMERZ_PASSWORD,
            "total_amount": f"{payment.amount:.2f}",
            "currency": "BDT",
            "tran_id": str(payment.reference),
            "success_url": back_url,
            "fail_url": back_url,
            "cancel_url": back_url,
            "ipn_url": ipn_url,
            "shipping_method": "NO",
            "product_name": f"Cake order {order.number}",
            "product_category": "Food",
            "product_profile": "general",
            "cus_name": order.name,
            # Customers give us no email address, so it is the shop's own.
            "cus_email": settings.SHOP_EMAIL,
            "cus_add1": order.place,
            "cus_city": order.place.rsplit(", ", 1)[-1],
            "cus_country": "Bangladesh",
            "cus_phone": order.phone,
        },
    )
    page = said.get("GatewayPageURL") or ""
    host = urllib.parse.urlparse(page)
    if said.get("status") != "SUCCESS" or host.scheme != "https":
        raise GatewayError(said.get("failedreason") or "The payment could not be started.")
    if not (host.hostname or "").endswith(".sslcommerz.com"):
        raise GatewayError("The payment page is not where it should be.")
    return page


def check(payment, val_id) -> str:
    """Ask SSLCommerz itself: "paid", "review" or "no". Never trust what a browser says."""
    said = _ask(
        f"{_host()}/validator/api/validationserverAPI.php?"
        + urllib.parse.urlencode(
            {
                "val_id": val_id,
                "store_id": settings.SSLCOMMERZ_STORE_ID,
                "store_passwd": settings.SSLCOMMERZ_PASSWORD,
                "format": "json",
            }
        )
    )
    if said.get("status") not in ("VALID", "VALIDATED"):
        return "no"
    try:
        amount = Decimal(str(said.get("amount")))
    except InvalidOperation:
        return "no"
    if said.get("tran_id") != str(payment.reference) or said.get("currency_type") != "BDT":
        return "no"
    if amount != payment.amount:
        return "no"
    return "review" if str(said.get("risk_level")) == "1" else "paid"
