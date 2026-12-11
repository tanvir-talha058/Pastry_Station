from modeltranslation.translator import TranslationOptions, register

from .models import Choice, Customisation, Design, Product, Variant


@register(Product)
class ProductTranslationOptions(TranslationOptions):
    fields = ("name", "description")


@register(Variant)
class VariantTranslationOptions(TranslationOptions):
    fields = ("name",)


@register(Design)
class DesignTranslationOptions(TranslationOptions):
    fields = ("name", "description")


@register([Customisation, Choice])
class NameTranslationOptions(TranslationOptions):
    fields = ("name",)
