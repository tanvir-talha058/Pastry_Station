from io import BytesIO
from pathlib import Path

from django import forms
from django.contrib import admin
from django.core.files.base import ContentFile
from django.db import models
from django.utils.html import format_html
from modeltranslation.admin import TranslationAdmin, TranslationTabularInline
from PIL import Image, ImageOps

from .models import Choice, Customisation, Design, Product, Variant

MAX_BYTES = 8 * 1024 * 1024
MAX_PIXELS = 40_000_000
PHOTO_SIZE = (1200, 1200)


class VariantInline(TranslationTabularInline):
    model = Variant
    extra = 0


@admin.register(Product)
class ProductAdmin(TranslationAdmin):
    list_display = ("name", "look", "position", "is_active")
    inlines = [VariantInline]


class ChoiceInline(TranslationTabularInline):
    model = Choice
    extra = 1


@admin.register(Customisation)
class CustomisationAdmin(TranslationAdmin):
    list_display = ("name", "kind", "required", "position", "is_active")
    inlines = [ChoiceInline]


class DesignForm(forms.ModelForm):
    def clean_image(self):
        """Shrink a new photo so the library loads fast. This also drops where it was taken."""
        image = self.cleaned_data["image"]
        if "image" not in self.changed_data or not image:
            return image
        if image.size > MAX_BYTES:
            raise forms.ValidationError("The photo must be 8 MB or smaller.")
        try:
            image.seek(0)
            with Image.open(image, formats=["JPEG", "PNG", "WEBP"]) as photo:
                if photo.width * photo.height > MAX_PIXELS:
                    raise forms.ValidationError("The photo must be 40 megapixels or smaller.")
                photo = ImageOps.exif_transpose(photo)
                photo.thumbnail(PHOTO_SIZE)
                smaller = BytesIO()
                has_alpha = photo.mode in ("RGBA", "LA", "PA") or "transparency" in photo.info
                photo.convert("RGBA" if has_alpha else "RGB").save(smaller, "WEBP", quality=82)
        except (OSError, SyntaxError) as error:
            raise forms.ValidationError("Use an undamaged JPG, PNG or WebP photo.") from error
        return ContentFile(smaller.getvalue(), name=Path(image.name).stem + ".webp")


@admin.register(Design)
class DesignAdmin(TranslationAdmin):
    form = DesignForm
    list_display = ("photo", "name", "occasion", "decoration", "price", "position", "is_active")
    list_display_links = ("photo", "name")
    list_editable = ("price", "position", "is_active")
    list_filter = ("occasion", "is_active")
    formfield_overrides = {models.ManyToManyField: {"widget": forms.CheckboxSelectMultiple}}
    search_fields = ("name",)

    @admin.display(description="photo")
    def photo(self, design):
        return format_html(
            '<img src="{}" alt="" style="height:64px;border-radius:8px">', design.image.url
        )
