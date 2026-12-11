from io import BytesIO
from pathlib import Path

from django import forms
from django.core.files.base import ContentFile
from django.utils.translation import gettext as _
from PIL import Image, ImageOps

MAX_BYTES = 8 * 1024 * 1024
MAX_PIXELS = 40_000_000
PHOTO_SIZE = (1200, 1200)


def shrink(image) -> ContentFile:
    """Make an uploaded photo small so pages load fast. This also drops where it was taken."""
    if image.size > MAX_BYTES:
        raise forms.ValidationError(_("The photo must be 8 MB or smaller."))
    try:
        image.seek(0)
        with Image.open(image, formats=["JPEG", "PNG", "WEBP"]) as photo:
            if photo.width * photo.height > MAX_PIXELS:
                raise forms.ValidationError(_("The photo must be 40 megapixels or smaller."))
            photo = ImageOps.exif_transpose(photo)
            photo.thumbnail(PHOTO_SIZE)
            smaller = BytesIO()
            has_alpha = photo.mode in ("RGBA", "LA", "PA") or "transparency" in photo.info
            photo.convert("RGBA" if has_alpha else "RGB").save(smaller, "WEBP", quality=82)
    except (OSError, SyntaxError, Image.DecompressionBombError) as error:
        raise forms.ValidationError(_("Use an undamaged JPG, PNG or WebP photo.")) from error
    return ContentFile(smaller.getvalue(), name=Path(image.name).stem + ".webp")
