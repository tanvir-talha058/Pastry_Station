from modeltranslation.translator import TranslationOptions, register

from .models import City, Hub, PickupPoint, Zone


@register([City, Hub, Zone, PickupPoint])
class NameTranslationOptions(TranslationOptions):
    fields = ("name",)
