"""Image validation, normalisation and safe on-disk storage."""
import io
import re
import uuid
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.errors import FileTooLargeError, InvalidImageError, NotFoundError

ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/jpg", "image/png", "image/webp"}
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_PIXELS = 40_000_000  # guard against decompression bombs
ID_PATTERN = re.compile(r"^[0-9a-f]{32}$")


@dataclass
class ProcessedImage:
    jpeg_bytes: bytes
    width: int
    height: int


def sanitize_filename(name: str | None) -> str:
    base = Path(name or "upload").name  # strip any directory components
    cleaned = re.sub(r"[^A-Za-z0-9._ -]", "_", base).strip(" .") or "upload"
    return cleaned[:120]


def validate_and_normalize(
    data: bytes, filename: str | None, content_type: str | None, max_bytes: int
) -> ProcessedImage:
    if not data:
        raise InvalidImageError("The uploaded file is empty.")
    if len(data) > max_bytes:
        raise FileTooLargeError(
            f"File is {len(data) / 1_048_576:.1f} MB; the limit is {max_bytes // 1_048_576} MB."
        )
    ext = Path(filename or "").suffix.lower()
    if ext and ext not in ALLOWED_EXTENSIONS:
        raise InvalidImageError("Unsupported file type. Use JPG, JPEG, PNG or WEBP.")
    if content_type and content_type.lower() not in ALLOWED_CONTENT_TYPES | {"application/octet-stream"}:
        raise InvalidImageError("Unsupported content type. Use JPG, JPEG, PNG or WEBP.")

    Image.MAX_IMAGE_PIXELS = MAX_PIXELS
    try:
        with Image.open(io.BytesIO(data)) as probe:
            fmt = probe.format
            probe.verify()
        if fmt not in ALLOWED_FORMATS:
            raise InvalidImageError(f"Detected format {fmt}; only JPG, PNG and WEBP are supported.")
        with Image.open(io.BytesIO(data)) as img:
            img = ImageOps.exif_transpose(img)
            if img.mode != "RGB":
                background = Image.new("RGB", img.size, (255, 255, 255))
                rgba = img.convert("RGBA")
                background.paste(rgba, mask=rgba.split()[-1])
                img = background
            out = io.BytesIO()
            img.save(out, format="JPEG", quality=92)
            return ProcessedImage(out.getvalue(), img.width, img.height)
    except InvalidImageError:
        raise
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError) as exc:
        raise InvalidImageError("The file is not a readable image.") from exc


def new_id() -> str:
    return uuid.uuid4().hex


def image_path(uploads_dir: Path, image_id: str) -> Path:
    if not ID_PATTERN.match(image_id):
        raise NotFoundError("Image not found.")
    path = (uploads_dir / f"{image_id}.jpg").resolve()
    if path.parent != uploads_dir.resolve():
        raise NotFoundError("Image not found.")
    return path


def save_image(uploads_dir: Path, image_id: str, jpeg_bytes: bytes) -> Path:
    uploads_dir.mkdir(parents=True, exist_ok=True)
    path = image_path(uploads_dir, image_id)
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(jpeg_bytes)
    tmp.replace(path)
    return path


def delete_image(uploads_dir: Path, image_id: str) -> None:
    try:
        image_path(uploads_dir, image_id).unlink(missing_ok=True)
    except NotFoundError:
        pass
