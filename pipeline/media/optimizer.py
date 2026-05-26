import os
from PIL import Image
import io
from ..utils.logger import get_logger

logger = get_logger(__name__)

MAX_WIDTH = 1200
WEBP_QUALITY = 82


def optimize_to_webp(image_bytes: bytes, output_path: str) -> bool:
    try:
        img = Image.open(io.BytesIO(image_bytes))

        if img.mode not in ("RGB", "RGBA"):
            img = img.convert("RGB")

        if img.width > MAX_WIDTH:
            ratio = MAX_WIDTH / img.width
            new_height = int(img.height * ratio)
            img = img.resize((MAX_WIDTH, new_height), Image.LANCZOS)

        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        img.save(output_path, "WEBP", quality=WEBP_QUALITY, method=6)

        file_size = os.path.getsize(output_path)
        logger.debug("Image optimized", path=output_path, size_kb=file_size // 1024)
        return True
    except Exception as e:
        logger.warning("Image optimization failed", path=output_path, error=str(e))
        return False


def is_tracking_pixel(image_bytes: bytes) -> bool:
    return len(image_bytes) < 5 * 1024


def get_image_mime(image_bytes: bytes) -> str | None:
    if image_bytes[:4] == b"\xff\xd8\xff\xe0" or image_bytes[:4] == b"\xff\xd8\xff\xe1":
        return "image/jpeg"
    if image_bytes[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if image_bytes[:4] == b"RIFF" and image_bytes[8:12] == b"WEBP":
        return "image/webp"
    if image_bytes[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    return None
