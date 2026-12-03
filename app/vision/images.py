"""Upload validation and preparation of images for the vision model."""

from __future__ import annotations

import base64
import io
from dataclasses import dataclass

from PIL import Image, ImageOps, UnidentifiedImageError

ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
MAX_SIDE = 1600
MIN_SIDE = 200
MAX_PIXELS = 40_000_000  # ~40 MP; larger "images" are refused before decoding (decompression bombs)
Image.MAX_IMAGE_PIXELS = MAX_PIXELS


class UploadError(ValueError):
    """A user-facing problem with an uploaded file."""


@dataclass
class PreparedImage:
    media_type: str
    b64: str
    width: int
    height: int


def prepare_image(data: bytes, filename: str, max_mb: float) -> PreparedImage:
    if not data:
        raise UploadError(f"'{filename}' is empty.")
    if len(data) > max_mb * 1024 * 1024:
        raise UploadError(f"'{filename}' is larger than {max_mb:g} MB. Please upload a smaller photo.")
    img: Image.Image
    try:
        probe = Image.open(io.BytesIO(data))
        if probe.size[0] * probe.size[1] > MAX_PIXELS:
            raise UploadError(f"'{filename}' has too many pixels. Please upload a normal phone photo.")
        probe.verify()  # detects truncated/corrupt files
        fmt = probe.format
        img = Image.open(io.BytesIO(data))
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, SyntaxError) as exc:
        raise UploadError(f"'{filename}' is not an image I can read. Use JPG, PNG or WEBP.") from exc
    if fmt not in ALLOWED_FORMATS:
        raise UploadError(f"'{filename}' is a {fmt} file. Use JPG, PNG or WEBP.")
    try:
        img.load()
    except (OSError, Image.DecompressionBombError) as exc:
        raise UploadError(f"'{filename}' looks damaged. Please take the photo again.") from exc
    img = ImageOps.exif_transpose(img) or img  # phone photos are often stored sideways
    if min(img.size) < MIN_SIDE:
        raise UploadError(f"'{filename}' is too small ({img.size[0]}×{img.size[1]}). Take a closer photo.")
    img = img.convert("RGB")
    img.thumbnail((MAX_SIDE, MAX_SIDE))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=88)  # re-encoding also drops EXIF metadata (GPS etc.)
    return PreparedImage("image/jpeg", base64.b64encode(buf.getvalue()).decode(), img.size[0], img.size[1])
