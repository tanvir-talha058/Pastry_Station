from decimal import Decimal
from io import BytesIO

import pytest
from django.conf import settings
from django.contrib.admin.sites import site
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image

from apps.catalogue.models import Choice, Customisation, Design, Product, Variant
from apps.catalogue.seed import seed_designs
from apps.core.photos import MAX_BYTES
from apps.orders.basket import Basket
from apps.orders.models import Order

from .test_shop import add, details, shop, whole  # noqa: F401

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("shop")]


def picture(size=(40, 30), kind="PNG", name="rose.png", mode="RGB"):
    data = BytesIO()
    Image.new(mode, size).save(data, kind)
    return SimpleUploadedFile(name, data.getvalue(), content_type="image/png")


@pytest.fixture
def colour():
    ask = Customisation.objects.create(name="Colour", required=True)
    Choice.objects.create(customisation=ask, name="Pink", price=0)
    Choice.objects.create(customisation=ask, name="Gold", price=50)
    return ask


@pytest.fixture
def toppers():
    ask = Customisation.objects.create(name="Toppers", kind="many")
    Choice.objects.create(customisation=ask, name="Star", price=20)
    Choice.objects.create(customisation=ask, name="Moon", price=30)
    return ask


@pytest.fixture
def writing():
    return Customisation.objects.create(name="Name on topper", kind="text", price=100)


@pytest.fixture
def rose(colour, toppers, writing):
    design = Design.objects.create(name="Rose", image=picture(), price=300)
    design.customisations.set([colour, toppers, writing])
    return design


def pick(name):
    return str(Choice.objects.get(name=name).pk)


def ask_for(design, **answers):
    """The posted fields for a design, by customisation name."""
    fields = {"design": design.pk}
    for ask in design.customisations.all():
        key = ask.name.split()[0].lower()
        if key in answers:
            fields[f"option-{design.pk}-{ask.pk}"] = answers[key]
    return fields


def basket_rows(client):
    return client.session.get("basket", [])


def test_product_page_shows_designs_and_their_options(client, rose):
    html = client.get(reverse("product", args=["premium-coconut"])).text
    for wanted in ("Rose", "Colour", "Gold +৳50", "Name on topper", rose.image.url):
        assert wanted in html


def test_design_link_preselects_it(client, rose):
    url = reverse("product", args=["premium-coconut"])
    html = client.get(url, {"design": rose.pk}).text
    assert 'data-decoration="" data-colour="" class="sr-only" checked' in html
    assert client.get(url, {"design": "x"}).status_code == 200
    assert f"design={rose.pk}" in client.get("/").text


def test_hidden_design_is_not_shown(client, rose):
    Design.objects.update(is_active=False)
    assert "Rose" not in client.get(reverse("product", args=["premium-coconut"])).text
    assert "Rose" not in client.get("/").text


def test_design_for_one_cake_is_not_offered_on_another(client, rose):
    rose.products.add(Product.objects.get(slug="vanilla"))
    assert "Rose" not in client.get(reverse("product", args=["premium-coconut"])).text
    assert "Rose" in client.get(reverse("product", args=["vanilla"])).text
    add(client, **ask_for(rose, colour=pick("Pink")))
    assert not basket_rows(client)


def test_order_records_the_design_and_its_price(client, rose, admin_client):
    answers = ask_for(
        rose, colour=pick("Gold"), toppers=[pick("Star"), pick("Moon")], name="  Mitu  "
    )
    add(client, message="Shubho", **answers)
    # 1000 cake + 300 design + 50 gold + 20 + 30 toppers + 100 writing
    basket = client.get(reverse("basket")).text
    assert "1,500" in basket and "Colour: Gold" in basket and "Name on topper: Mitu" in basket
    assert "Colour: Gold" in client.get(reverse("checkout")).text
    response = client.post(reverse("checkout"), details(expected_total="1600.00"))
    order = Order.objects.get()
    item = order.items.get()
    assert (order.total, item.unit_price, item.design_name) == (1600, 1500, "Rose")
    assert [(o["name"], o["value"], o["price"]) for o in item.options] == [
        ("Colour", "Gold", "50.00"),
        ("Toppers", "Star", "20.00"),
        ("Toppers", "Moon", "30.00"),
        ("Name on topper", "Mitu", "100.00"),
    ]
    photo = rose.image.url
    page = client.get(response.url).text
    assert photo in page and "Name on topper: Mitu" in page
    detail = admin_client.get(reverse("admin:orders_order_change", args=[order.pk])).text
    assert photo in detail and "Name on topper: Mitu" in detail


def test_later_edits_leave_an_order_alone(client, rose):
    add(client, **ask_for(rose, colour=pick("Pink")))
    client.post(reverse("checkout"), details(expected_total="1400.00"))
    before = Order.objects.get().items.get()
    rose.image = picture(name="other.png")
    rose.price = 1
    rose.save()
    rose.delete()
    after = Order.objects.get().items.get()
    assert (after.unit_price, after.design_name, after.design_image.name, after.design) == (
        1300,
        "Rose",
        before.design_image.name,
        None,
    )


def test_options_are_checked(client, rose):
    other = Choice.objects.create(
        customisation=Customisation.objects.create(name="Other"), name="Nope"
    )
    for answers in (
        {},
        {"colour": ""},
        {"colour": "x"},
        {"colour": str(other.pk)},
        {"colour": [pick("Pink"), pick("Gold")]},
        {"colour": pick("Pink"), "toppers": pick("Gold")},
        {"colour": pick("Pink"), "name": "x" * 61},
    ):
        response = add(client, **ask_for(rose, **answers))
        assert response.url == whole().product.get_absolute_url()
        assert not basket_rows(client), answers
    assert "error" in client.get(response.url).text
    add(client, design=9999)
    add(client, design="x")
    assert not basket_rows(client)


def test_slice_never_takes_a_design(client, rose):
    piece = Variant.objects.get(product__slug="premium-coconut", is_slice=True)
    add(client, variant=piece.pk, **ask_for(rose))
    assert basket_rows(client)[0]["design"] is None


def test_same_cake_joins_and_different_options_stay_apart(client, rose):
    for colour in ("Pink", "Gold", "Pink"):
        add(client, **ask_for(rose, colour=pick(colour)))
    add(client)
    assert [row["quantity"] for row in basket_rows(client)] == [2, 1, 1]


@pytest.mark.parametrize("url", ["basket", "checkout"])
def test_withdrawn_design_leaves_the_basket_and_says_so(client, rose, url):
    add(client)
    add(client, **ask_for(rose, colour=pick("Pink")))
    Design.objects.update(is_active=False)
    html = client.get(reverse(url), follow=True).text
    assert "no longer available" in html
    assert len(basket_rows(client)) == 1


def test_order_is_not_placed_without_the_withdrawn_cake(client, rose):
    add(client)
    add(client, **ask_for(rose, colour=pick("Pink")))
    Design.objects.update(is_active=False)
    client.post(reverse("checkout"), details())
    assert not Order.objects.exists()


def test_price_change_is_noticed_at_checkout(client, rose):
    add(client, **ask_for(rose, colour=pick("Pink")))
    Design.objects.update(price=Decimal("500"))
    html = client.post(reverse("checkout"), details(expected_total="1400.00")).text
    assert "A price has changed" in html
    assert not Order.objects.exists()


def test_basket_saved_before_designs_existed_still_works(client, rf):
    request = rf.get("/")
    request.session = {
        "basket": [{"key": "a", "variant": whole().pk, "quantity": 1, "message": ""}]
    }
    assert Basket(request).lines()[0].total == 1000


def upload(client, image, **change):
    data = {
        "name_en": "Tulip",
        "price": "250",
        "position": "0",
        "occasion": "birthday",
        "extra_hours": 0,
        "is_active": "on",
        "image": image,
    }
    return client.post(reverse("admin:catalogue_design_add"), {**data, **change})


def test_admin_uploads_a_design_and_it_is_shrunk(admin_client):
    assert upload(admin_client, picture((3000, 1500))).status_code == 302
    design = Design.objects.get()
    assert (design.price, design.image.width, design.image.height) == (250, 1200, 600)
    assert design.image.name.endswith(".webp")
    assert "Tulip" in admin_client.get(reverse("admin:catalogue_design_changelist")).text
    edit = reverse("admin:catalogue_design_change", args=[design.pk])
    name = design.image.name
    data = {
        "name_en": "Tulip",
        "price": "260",
        "position": "0",
        "occasion": "birthday",
        "extra_hours": 0,
        "is_active": "on",
    }
    assert admin_client.post(edit, data).status_code == 302
    design.refresh_from_db()
    assert (design.price, design.image.name) == (260, name)


@pytest.mark.parametrize("mode", ["RGBA", "P", "L", "CMYK"])
def test_admin_accepts_every_kind_of_photo(admin_client, mode):
    kind, name = ("JPEG", "a.jpg") if mode == "CMYK" else ("PNG", "a.png")
    assert upload(admin_client, picture(kind=kind, name=name, mode=mode)).status_code == 302


@pytest.mark.parametrize(
    "image",
    [
        SimpleUploadedFile("a.png", b"not a picture"),
        SimpleUploadedFile("a.svg", b"<svg xmlns='http://www.w3.org/2000/svg'/>"),
        SimpleUploadedFile("a.png", b"x" * (MAX_BYTES + 1)),
    ],
)
def test_admin_refuses_a_bad_photo(admin_client, image):
    assert upload(admin_client, image).status_code == 200
    assert not Design.objects.exists()


def test_admin_refuses_a_gif_and_a_negative_price(admin_client):
    assert upload(admin_client, picture(kind="GIF", name="a.gif")).status_code == 200
    assert upload(admin_client, picture(), price="-1").status_code == 200


def test_every_admin_page_opens(admin_client, rose):
    add(admin_client)
    admin_client.post(reverse("checkout"), details())
    for model, admin in site._registry.items():
        base = f"admin:{model._meta.app_label}_{model._meta.model_name}"
        assert admin_client.get(reverse(f"{base}_changelist")).status_code == 200, model
        row = model.objects.first()
        if row:
            url = reverse(f"{base}_change", args=[row.pk])
            assert admin_client.get(url).status_code == 200, model
        if admin.has_add_permission(admin_client.get("/admin/").wsgi_request):
            assert admin_client.get(reverse(f"{base}_add")).status_code == 200, model


def test_unknown_page_is_a_proper_404(client):
    response = client.get("/nothing/")
    assert response.status_code == 404
    assert "Page not found" in response.text


def gallery(client, **query):
    html = client.get(reverse("designs"), query).text
    return [name for name in ("Rose", "Tulip") if f">{name}</span>" in html]


def test_gallery_filters_by_occasion_and_sorts_by_price(client, rose):
    Design.objects.create(name="Tulip", image=picture(), price=100, occasion="wedding")
    assert gallery(client) == ["Rose", "Tulip"]
    assert gallery(client, occasion="wedding") == ["Tulip"]
    assert gallery(client, occasion="nonsense", sort="nonsense") == ["Rose", "Tulip"]
    html = client.get(reverse("designs"), {"sort": "low"}).text
    assert html.index("Tulip") < html.index("Rose")
    html = client.get(reverse("designs"), {"sort": "high"}).text
    assert html.index("Rose") < html.index("Tulip")


def test_gallery_leaves_out_hidden_designs_and_those_with_no_cake(client, rose):
    cake = Product.objects.get(slug="vanilla")
    rose.products.set([cake])
    assert gallery(client) == ["Rose"]
    Product.objects.filter(pk=cake.pk).update(is_active=False)
    assert gallery(client) == []
    Product.objects.filter(pk=cake.pk).update(is_active=True)
    Design.objects.update(is_active=False)
    assert gallery(client) == []


def test_gallery_preview_is_safe_to_put_in_the_page(client, rose):
    Design.objects.update(name='"><script>alert(1)</script>', name_en='"><script>alert(1)</script>')
    assert "<script>alert(1)" not in client.get(reverse("designs")).text


def test_starter_designs_are_added_once_and_can_all_be_ordered(client):
    assert seed_designs() == 10
    Design.objects.filter(name_en="Rose garden").update(price=1)
    assert seed_designs() == 0
    assert Design.objects.get(name_en="Rose garden").price == 1
    design = Design.objects.get(name_en="Berry crown")
    add(client, design=design.pk)
    client.post(reverse("checkout"), details(expected_total=str(1100 + design.price)))
    assert Order.objects.get().items.get().design_name == "Berry crown"


def test_every_3d_design_and_cake_is_drawn_by_the_scripts():
    """The names in the admin must be ones the 3D cake knows."""
    folder = settings.BASE_DIR / "static" / "js"
    decorations = (folder / "decorations.js").read_text(encoding="utf-8")
    cakes = (folder / "cake3d.js").read_text(encoding="utf-8")
    for name in Design.Decoration.values:
        assert f"\n  {name}(" in decorations
    for name in Product.Look.values:
        assert f"\n  {name}: {{" in cakes


@pytest.mark.parametrize("value", ["red", "#12345", "#12345g", "url(x)", "#123456;x"])
def test_only_real_colours_are_accepted(rose, value):
    rose.colour = value
    with pytest.raises(ValidationError):
        rose.clean_fields(exclude=["image"])
