"""Validate image bytes and store only a square, metadata-free JPEG thumbnail."""

from io import BytesIO

from fastapi import HTTPException
from PIL import Image, ImageOps


def avatar_jpeg(data: bytes) -> bytes:
    if len(data) > 5 * 1024 * 1024:
        raise HTTPException(413, "Choose a photo smaller than 5 MB.")
    try:
        with Image.open(BytesIO(data), formats=["JPEG", "PNG", "WEBP"]) as image:
            if image.width * image.height > 25_000_000:
                raise HTTPException(413, "Choose a photo under 25 megapixels.")
            if getattr(image, "is_animated", False):
                raise HTTPException(422, "Choose a still photo.")
            image.draft("RGB", (640, 640))
            square = ImageOps.fit(
                ImageOps.exif_transpose(image), (320, 320), method=Image.Resampling.LANCZOS
            )
            rgb = Image.new("RGB", square.size, "white")
            rgba = square.convert("RGBA")
            rgb.paste(rgba, mask=rgba.getchannel("A"))
            output = BytesIO()
            rgb.save(output, "JPEG", quality=89, optimize=True)
            return output.getvalue()
    except (
        Image.DecompressionBombError,
        OSError,
        SyntaxError,
        ValueError,
        TypeError,
        OverflowError,
    ) as exc:
        raise HTTPException(422, "Choose a readable JPEG, PNG or WebP photo.") from exc
