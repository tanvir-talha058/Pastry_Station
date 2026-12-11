from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from apps.catalogue.customise import InvalidAnswer, check_answers, read_answers
from apps.catalogue.selectors import designs, variants_on_sale
from apps.core.limits import allow
from apps.core.routing import vendor_for
from apps.core.settings_service import get_setting
from apps.notify.codes import check_code, phone_check_on, send_code
from apps.notify.services import sms_on
from apps.payments.services import due_now, online_on

from . import photos
from .basket import Basket
from .forms import AddForm, CheckoutForm, FindForm, PlaceForm, QuantityForm, ReviewForm
from .models import Order, Review
from .selectors import open_order
from .services import (
    CouponRefused,
    PriceChanged,
    SlotUnavailable,
    TooManyOrders,
    check_coupon,
    find_coupon,
    place_order,
    quote,
    slots_for,
    subtotal_of,
)


def _prune(request, mine) -> bool:
    pruned = mine.prune()
    if pruned:
        text = _("Something in your basket is no longer available, so it was removed.")
        messages.error(request, text)
    return pruned


def _photo(request, form, variant) -> str:
    upload = form.cleaned_data["photo"]
    if not upload or variant.is_slice or photos.photo_price() is None:
        return ""
    if not allow(f"photo:{request.META['REMOTE_ADDR']}", 30, 3600):
        raise ValidationError(_("Too many photos. Try again in an hour."))
    return photos.keep(upload)


def basket(request):
    mine = Basket(request)
    if request.method == "POST":
        form = AddForm(request.POST, request.FILES)
        variant = form.is_valid() and (
            variants_on_sale().filter(pk=form.cleaned_data["variant"]).first()
        )
        if not variant:
            messages.error(request, _("That cake could not be added. Check the quantity."))
            return redirect("basket")
        design, answers, photo = None, {}, ""
        try:
            if (chosen := form.cleaned_data["design"]) and not variant.is_slice:
                design = designs().filter(pk=chosen).first()
                if not design or not design.fits(variant.product):
                    raise InvalidAnswer(_("That design is no longer available. Choose another."))
                if not design.fits_size(variant):
                    raise InvalidAnswer(_("That design needs a bigger cake. Choose another size."))
                answers = read_answers(design, request.POST)
                check_answers(design, answers)
            photo = _photo(request, form, variant)
        except InvalidAnswer as error:
            messages.error(request, str(error))
            return redirect(variant.product)
        except ValidationError as error:
            messages.error(request, error.messages[0])
            return redirect(variant.product)
        mine.add(
            variant,
            form.cleaned_data["quantity"],
            form.cleaned_data["message"],
            design,
            answers,
            photo,
        )
        return redirect("basket")
    _prune(request, mine)
    lines = mine.lines()
    return render(
        request,
        "orders/basket.html",
        {"lines": lines, "subtotal": subtotal_of(lines)} | _coupon_context(mine, lines),
    )


def _coupon_context(mine, lines) -> dict:
    coupon = mine.coupon(lines)
    return {
        "coupon": coupon,
        "discount": coupon.discount_on(subtotal_of(lines)) if coupon else 0,
    }


@require_POST
def coupon(request):
    mine = Basket(request)
    code = request.POST.get("code", "")
    if not code.strip():
        mine.set_coupon("")
    elif not allow(f"coupon:{request.META['REMOTE_ADDR']}", 30, 600):
        messages.error(request, _("Too many tries. Wait a few minutes."))
    else:
        try:
            check_coupon(find_coupon(code), subtotal_of(mine.lines()))
        except CouponRefused as error:
            messages.error(request, str(error))
        else:
            mine.set_coupon(code)
    return redirect("basket")


@require_POST
def basket_line(request, key):
    form = QuantityForm(request.POST)
    if form.is_valid():
        Basket(request).set_quantity(key, form.cleaned_data["quantity"])
    else:
        messages.error(request, _("Choose a quantity from 1 to 20."))
    return redirect("basket")


def _slot_context(data, lines, coupon=None) -> dict:
    form = PlaceForm(data)
    if not form.is_valid():
        return {}
    place, date = form.cleaned_data["place"], form.cleaned_data["date"]
    money = quote(lines, place, coupon)
    return {
        "slots": slots_for(vendor_for(place), date, lines),
        "vendor": vendor_for(place),
        "chosen": data.get("slot"),
        "quote": money,
        "expected_total": f"{money.total:.2f}",
    }


def slots(request):
    """Fragment: the times and total for the place and day chosen so far."""
    mine = Basket(request)
    lines = mine.lines()
    context = _slot_context(request.GET, lines, mine.coupon(lines)) if lines else {}
    return render(request, "orders/_slots.html", context)


def checkout(request):
    mine = Basket(request)
    if _prune(request, mine):
        return redirect("basket")
    lines = mine.lines()
    if not lines:
        return redirect("basket")
    coupon = mine.coupon(lines)
    form = CheckoutForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        order = _place(request, form, mine, lines, coupon)
        if order:
            mine.clear()
            return redirect(order)
        coupon = mine.coupon(lines)
    else:
        mine.checkout_key()
    context = {
        "form": form,
        "lines": lines,
        "can_remind": sms_on(),
        "pays_online": online_on(),
    }
    return render(
        request, "orders/checkout.html", context | _slot_context(request.POST, lines, coupon)
    )


def _phone_is_proven(request, form, phone) -> bool:
    """Check the code texted to the customer, or send one."""
    if not phone_check_on() or request.session.get("proven_phone") == phone:
        return True
    form.needs_code = True
    code = form.cleaned_data["code"]
    if code and "resend" not in request.POST:
        if check_code(phone, code):
            request.session["proven_phone"] = phone
            return True
        form.add_error("code", _("That code is wrong or too old. Try again or get a new one."))
    elif send_code(phone, request.META["REMOTE_ADDR"]):
        form.sent_code = True
    else:
        form.add_error("code", _("Too many codes. Wait a few minutes."))
    return False


def _place(request, form, mine, lines, coupon) -> Order | None:
    """Place the order, or put what is wrong on the form."""
    details = {name: value for name, value in form.cleaned_data.items() if name != "code"}
    details["remind"] = details["remind"] and sms_on()
    if not _phone_is_proven(request, form, details["phone"]):
        return None
    hourly = get_setting("max_orders_per_hour", 30)
    try:
        if not allow(f"order:{request.META['REMOTE_ADDR']}", hourly, 3600):
            raise TooManyOrders
        return place_order(lines=lines, checkout_key=mine.checkout_key(), coupon=coupon, **details)
    except SlotUnavailable:
        form.add_error("slot", _("That time is no longer available. Choose another."))
    except PriceChanged:
        form.add_error(None, _("A price has changed. Check the new total, then order again."))
    except CouponRefused as error:
        mine.set_coupon("")
        form.add_error(None, _("%(reason)s We took it off your order.") % {"reason": error})
    except TooManyOrders:
        form.add_error(None, _("You have orders waiting for us to confirm. Call us to order more."))
    return None


def order(request, token):
    found = get_object_or_404(Order, token=token)
    done = found.status == Order.Status.COMPLETED
    review = Review.objects.filter(order=found).first()
    return render(
        request,
        "orders/order.html",
        {
            "order": found,
            "review": review,
            "can_review": done and not review,
            "due": due_now(found),
            "pays_online": online_on(),
        },
    )


@require_POST
def review(request, token):
    found = get_object_or_404(Order, token=token, status=Order.Status.COMPLETED)
    form = ReviewForm(request.POST)
    if form.is_valid():
        Review.objects.get_or_create(order=found, defaults=form.cleaned_data)
        messages.success(request, _("Thank you for your review."))
    else:
        messages.error(request, _("Choose from 1 to 5 stars."))
    return redirect(found)


@require_POST
def again(request, token):
    """Put the same cakes in the basket, as far as they can still be made."""
    found = get_object_or_404(Order, token=token)
    mine = Basket(request)
    variants = variants_on_sale()
    missing = False
    for item in found.items.all():
        variant = variants.filter(pk=item.variant_id).first()
        design = designs().filter(pk=item.design_id).first() if item.design_id else None
        photo = item.photo.name if item.photo else ""
        try:
            if not variant or (item.design_name and not design):
                raise InvalidAnswer
            if design:
                if not (design.fits(variant.product) and design.fits_size(variant)):
                    raise InvalidAnswer
                check_answers(design, item.answers)
            if photo and (photos.photo_price() is None or not photos.is_kept(photo)):
                raise InvalidAnswer
        except InvalidAnswer:
            missing = True
            continue
        mine.add(variant, min(item.quantity, 20), item.message, design, item.answers, photo)
    if missing:
        messages.error(request, _("Some of it is no longer available, so choose that again."))
    return redirect("basket")


def find(request):
    form = FindForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        phone, address = form.cleaned_data["phone"], request.META["REMOTE_ADDR"]
        if not allow(f"find:{phone}", 10, 900) or not allow(f"find-ip:{address}", 30, 900):
            form.add_error(None, _("Too many tries. Wait a few minutes."))
        elif found := open_order(phone, form.cleaned_data["number"]):
            return redirect(found)
        else:
            form.add_error(None, _("No order has that phone and number. Check both."))
    return render(request, "orders/find.html", {"form": form})
