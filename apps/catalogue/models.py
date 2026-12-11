from django.core.validators import FileExtensionValidator, MinValueValidator, RegexValidator
from django.db import models
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from apps.core.models import TimeStampedModel


class Product(TimeStampedModel):
    class Look(models.TextChoices):
        """How the drawn cake looks. The values are the flavours in static/js/cake3d.js."""

        COCONUT = "coconut", _("Premium Coconut")
        CREAMY = "creamy", _("Creamy")
        PANDAN = "pandan", _("Pandan")
        CHOCOLATE = "chocolate", _("Chocolate")
        VANILLA = "vanilla", _("Vanilla")
        RED_VELVET = "redvelvet", _("Red Velvet")
        MANGO = "mango", _("Mango")
        STRAWBERRY = "strawberry", _("Strawberry")
        BLUEBERRY = "blueberry", _("Blueberry")
        COFFEE = "coffee", _("Coffee")

    name = models.CharField(_("name"), max_length=100)
    slug = models.SlugField(unique=True)
    description = models.TextField(_("description"), blank=True)
    look = models.CharField(max_length=20, choices=Look.choices, default=Look.COCONUT)
    position = models.PositiveSmallIntegerField(default=0)
    photo = models.ImageField(
        _("photo"),
        upload_to="cakes/",
        blank=True,
        validators=[FileExtensionValidator(["jpg", "jpeg", "png", "webp"])],
        help_text="A real photo of the cake. Shown in place of the drawing.",
    )
    lead_time_hours = models.PositiveSmallIntegerField(
        null=True, blank=True, help_text="Leave empty to use the default_lead_time_hours setting."
    )

    class Meta:
        ordering = ["position", "pk"]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("product", args=[self.slug])


class Variant(TimeStampedModel):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="variants")
    name = models.CharField(_("size"), max_length=50)
    price = models.DecimalField(
        _("price (BDT)"), max_digits=12, decimal_places=2, validators=[MinValueValidator(0)]
    )
    is_slice = models.BooleanField(default=False)
    pounds = models.DecimalField(
        _("pounds"),
        max_digits=4,
        decimal_places=1,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
        help_text="Such as 2 for a 2 lb cake. Some designs need a cake of a certain size.",
    )
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["position", "pk"]
        constraints = [
            models.CheckConstraint(condition=models.Q(price__gte=0), name="variant_price_gte_0")
        ]

    def __str__(self):
        return f"{self.product}, {self.name}"


def _price(label, **kwargs):
    return models.DecimalField(
        label,
        max_digits=12,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
        **kwargs,
    )


def _colour(**kwargs):
    return models.CharField(
        _("colour"),
        max_length=7,
        blank=True,
        validators=[RegexValidator(r"^#[0-9a-fA-F]{6}\Z", _("Use a colour like #d98fa3."))],
        **kwargs,
    )


class Customisation(TimeStampedModel):
    """A question a design asks the customer, such as the colour of its icing."""

    class Kind(models.TextChoices):
        ONE = "one", _("Customer picks one choice")
        MANY = "many", _("Customer picks any number of choices")
        TEXT = "text", _("Customer writes something")

    name = models.CharField(_("name"), max_length=60)
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.ONE)
    required = models.BooleanField(default=False)
    price = _price(
        _("price for writing (BDT)"),
        help_text="Added when the customer writes something. Choices have their own prices.",
    )
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["position", "pk"]

    def __str__(self):
        return self.name


class Choice(TimeStampedModel):
    customisation = models.ForeignKey(
        Customisation, on_delete=models.CASCADE, related_name="choices"
    )
    name = models.CharField(_("name"), max_length=60)
    price = _price(_("added price (BDT)"))
    colour = _colour(
        help_text="Such as #d98fa3. Shown as a swatch, and changes the colour of the 3D design."
    )
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["position", "pk"]

    def __str__(self):
        return self.name


class Design(TimeStampedModel):
    """A decoration in the design library, made on top of a whole cake."""

    class Occasion(models.TextChoices):
        BIRTHDAY = "birthday", _("Birthday")
        WEDDING = "wedding", _("Wedding")
        ANNIVERSARY = "anniversary", _("Anniversary")
        EID = "eid", _("Eid")
        BABY = "baby", _("New baby")
        ANYTIME = "anytime", _("Any day")

    class Decoration(models.TextChoices):
        """Designs the 3D cake can wear. The values are those in static/js/decorations.js."""

        ROSES = "roses", _("Roses")
        BERRIES = "berries", _("Berries")
        MACARONS = "macarons", _("Macarons")
        GILDED = "gilded", _("Gold drip")
        PARTY = "party", _("Candles and sprinkles")
        TIERED = "tiered", _("Two tiers with pearls")
        CRESCENT = "crescent", _("Moon and stars")
        BUTTERFLIES = "butterflies", _("Butterflies")
        HEARTS = "hearts", _("Hearts")
        RAINBOW = "rainbow", _("Rainbow")

    name = models.CharField(_("name"), max_length=100)
    description = models.CharField(_("description"), max_length=200, blank=True)
    image = models.ImageField(
        _("photo"),
        upload_to="designs/",
        validators=[FileExtensionValidator(["jpg", "jpeg", "png", "webp"])],
        help_text="JPG, PNG or WebP, up to 8 MB.",
    )
    price = _price(
        _("added price (BDT)"), help_text="Added to the price of the cake. 0 makes it free."
    )
    occasion = models.CharField(
        _("occasion"), max_length=20, choices=Occasion.choices, default=Occasion.ANYTIME
    )
    decoration = models.CharField(
        _("3D design"),
        max_length=20,
        blank=True,
        choices=Decoration.choices,
        help_text="Customers can turn and write on it. Leave empty to show the photo instead.",
    )
    colour = _colour(help_text="Main colour of the 3D design, such as #d98fa3.")
    products = models.ManyToManyField(
        Product,
        blank=True,
        related_name="designs",
        verbose_name=_("cakes"),
        help_text="The cakes it can go on. Leave empty for every cake.",
    )
    min_pounds = models.DecimalField(
        _("smallest cake (pounds)"),
        max_digits=4,
        decimal_places=1,
        null=True,
        blank=True,
        help_text="Leave empty if it fits every size.",
    )
    extra_hours = models.PositiveSmallIntegerField(
        _("extra hours to make"), default=0, help_text="Added to the notice the cake needs."
    )
    customisations = models.ManyToManyField(Customisation, blank=True, related_name="designs")
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["position", "pk"]

    def __str__(self):
        return self.name

    def fits(self, product) -> bool:
        products = self.products.all()
        return not products or product in products

    def fits_size(self, variant) -> bool:
        """Whether a cake of this size can carry it."""
        if variant.is_slice:
            return False
        return not self.min_pounds or (variant.pounds or 0) >= self.min_pounds
