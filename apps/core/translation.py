from modeltranslation.translator import TranslationOptions, register

from .models import City, Hub, Page, PickupPoint, Zone


@register(Page)
class PageTranslationOptions(TranslationOptions):
    fields = ("title", "body")


@register([City, Hub, Zone, PickupPoint])
class NameTranslationOptions(TranslationOptions):
    fields = ("name",)
