from django import forms
from django.contrib import admin
from django.db import models
from django.utils.html import format_html
from modeltranslation.admin import TranslationAdmin, TranslationTabularInline

from apps.core.photos import shrink

from .models import Choice, Customisation, Design, Product, Variant


class VariantInline(TranslationTabularInline):
    model = Variant
    extra = 0


class ProductForm(forms.ModelForm):
    def clean_photo(self):
        photo = self.cleaned_data["photo"]
        return shrink(photo) if photo and "photo" in self.changed_data else photo


@admin.register(Product)
class ProductAdmin(TranslationAdmin):
    form = ProductForm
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
        return shrink(image)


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
