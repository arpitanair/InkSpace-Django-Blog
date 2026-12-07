from io import BytesIO
from pathlib import Path
import warnings

from django.core.exceptions import ValidationError
from PIL import Image


MAX_COVER_BYTES = 5 * 1024 * 1024
MAX_COVER_DIMENSION = 6000
MAX_COVER_PIXELS = 25_000_000
COVER_FORMATS = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".webp": "WEBP"}


def validate_cover_image(value):
    """Check actual raster data, with bounded file size and decoded dimensions."""
    if not value:
        return
    extension = Path(value.name).suffix.lower()
    if extension not in COVER_FORMATS:
        raise ValidationError("Please upload a JPEG, PNG or WebP image.")
    try:
        if value.size > MAX_COVER_BYTES:
            raise ValidationError("Your cover must be 5 MiB or smaller.")
        was_closed = value.closed
        original_position = value.tell()
        try:
            value.seek(0)
            data = value.read(MAX_COVER_BYTES + 1)
        finally:
            if was_closed:
                # Existing FieldFiles are lazily opened above; release handles we own.
                value.close()
            else:
                value.seek(original_position)
        if len(data) > MAX_COVER_BYTES:
            raise ValidationError("Your cover must be 5 MiB or smaller.")
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(data)) as image:
                if image.format != COVER_FORMATS[extension]:
                    raise ValidationError("The image contents must match its JPEG, PNG or WebP file extension.")
                width, height = image.size
                if max(width, height) > MAX_COVER_DIMENSION or width * height > MAX_COVER_PIXELS:
                    raise ValidationError("Use an image up to 6000 pixels per side and 25 megapixels in total.")
                image.verify()
            # Verification checks structure; loading also rejects incomplete raster data.
            with Image.open(BytesIO(data)) as image:
                image.load()
    except (OSError, ValueError, Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise ValidationError("Please choose a valid, undamaged JPEG, PNG or WebP image.") from exc
