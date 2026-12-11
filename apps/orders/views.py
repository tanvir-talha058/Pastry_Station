from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from apps.catalogue.customise import InvalidAnswer, check_answers, read_answers
from apps.catalogue.selectors import designs, variants_on_sale
from apps.core.routing import vendor_for

from .basket import Basket
from .forms import AddForm, CheckoutForm, PlaceForm, QuantityForm
from .models import Order
from .services import PriceChanged, SlotUnavailable, place_order, quote, slots_for


def _prune(request, mine) -> bool:
    pruned = mine.prune()
    if pruned:
        text = _("Something in your basket is no longer available, so it was removed.")
        messages.error(request, text)
    return pruned


def basket(request):
    mine = Basket(request)
    if request.method == "POST":
        form = AddForm(request.POST)
        variant = form.is_valid() and (
            variants_on_sale().filter(pk=form.cleaned_data["variant"]).first()
        )
        if not variant:
            messages.error(request, _("That cake could not be added. Check the quantity."))
            return redirect("basket")
        design, answers = None, {}
        if (chosen := form.cleaned_data["design"]) and not variant.is_slice:
            design = designs().filter(pk=chosen).first()
            try:
                if not design or not design.fits(variant.product):
                    raise InvalidAnswer(_("That design is no longer available. Choose another."))
                answers = read_answers(design, request.POST)
                check_answers(design, answers)
            except InvalidAnswer as error:
                messages.error(request, str(error))
                return redirect(variant.product)
        mine.add(
            variant,
            form.cleaned_data["quantity"],
            form.cleaned_data["message"],
            design,
            answers,
        )
        return redirect("basket")
    _prune(request, mine)
    lines = mine.lines()
    return render(
        request,
        "orders/basket.html",
        {"lines": lines, "subtotal": sum(line.total for line in lines)},
    )


@require_POST
def basket_line(request, key):
    form = QuantityForm(request.POST)
    if form.is_valid():
        Basket(request).set_quantity(key, form.cleaned_data["quantity"])
    else:
        messages.error(request, _("Choose a quantity from 1 to 20."))
    return redirect("basket")


def _slot_context(data, lines) -> dict:
    form = PlaceForm(data)
    if not form.is_valid():
        return {}
    place, date = form.cleaned_data["place"], form.cleaned_data["date"]
    money = quote(lines, place)
    return {
        "slots": slots_for(vendor_for(place), date, lines),
        "vendor": vendor_for(place),
        "chosen": data.get("slot"),
        "quote": money,
        "expected_total": f"{money.total:.2f}",
    }


def slots(request):
    """Fragment: the times and total for the place and day chosen so far."""
    lines = Basket(request).lines()
    return render(request, "orders/_slots.html", _slot_context(request.GET, lines) if lines else {})


def checkout(request):
    mine = Basket(request)
    if _prune(request, mine):
        return redirect("basket")
    lines = mine.lines()
    if not lines:
        return redirect("basket")
    form = CheckoutForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            order = place_order(lines=lines, checkout_key=mine.checkout_key(), **form.cleaned_data)
        except SlotUnavailable:
            form.add_error("slot", _("That time is no longer available. Choose another."))
        except PriceChanged:
            form.add_error(None, _("A price has changed. Check the new total, then order again."))
        else:
            mine.clear()
            return redirect(order)
    else:
        mine.checkout_key()
    context = {"form": form, "lines": lines, "subtotal": sum(line.total for line in lines)}
    return render(request, "orders/checkout.html", context | _slot_context(request.POST, lines))


def order(request, token):
    return render(request, "orders/order.html", {"order": get_object_or_404(Order, token=token)})
