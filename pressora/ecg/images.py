"""Bounded, in-memory validation and metadata-free display preview."""
import base64
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path

from PIL import Image

MAX_BYTES = 8 * 1024 * 1024
FORMATS = {".jpeg": "JPEG", ".jpg": "JPEG", ".png": "PNG"}


@dataclass(frozen=True)
class ImageInput:
    name: str
    data: bytes = field(repr=False)
    preview: str = field(repr=False)


def validate(name, data):
    if not 0 < len(data) <= MAX_BYTES:
        raise ValueError("Select a nonempty file up to 8 MiB.")
    try:
        with Image.open(BytesIO(data)) as im:
            if im.format != FORMATS.get(Path(name).suffix.lower()) or getattr(im,"n_frames",1) != 1:
                raise ValueError
            if max(im.size) > 8192 or im.width * im.height > 12000000:
                raise ValueError
            if im.format == "JPEG" and not data.rstrip().endswith(b"\xff\xd9"):
                raise ValueError
            im.verify()
        with Image.open(BytesIO(data)) as im:
            rgb = im.convert("RGB")
            rgb.thumbnail((640, 420))
            rgb.info.clear()
            preview = BytesIO()
            rgb.save(preview, format="PNG")
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError) as exc:
        raise ValueError("Use a readable, single JPEG or PNG up to 12 megapixels.") from exc
    return ImageInput(Path(name).name, data, base64.b64encode(preview.getvalue()).decode("ascii"))

