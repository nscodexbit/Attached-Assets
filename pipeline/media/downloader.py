import asyncio
import os
from ..utils.http import fetch_bytes
from ..utils.logger import get_logger
from .optimizer import optimize_to_webp, is_tracking_pixel, get_image_mime
from .namer import generate_seo_filename, generate_alt_text

logger = get_logger(__name__)

MAX_CONCURRENT_DOWNLOADS = 10
MEDIA_DIR = "pipeline/media_cache"


async def process_article_media(
    article: dict,
    refined: dict,
    article_id: int,
    proxy: str | None = None,
) -> list[dict]:
    images = article.get("images", [])
    if not images:
        return []

    slug = refined.get("slug", f"article-{article_id}")
    title = refined.get("title", article.get("title", ""))
    body_text = article.get("body_text", "")

    unique_images = _deduplicate_images(images)
    logger.info("Processing media", article_id=article_id, image_count=len(unique_images))

    semaphore = asyncio.Semaphore(MAX_CONCURRENT_DOWNLOADS)
    tasks = [
        _download_and_process(img, i, slug, title, body_text, semaphore, proxy)
        for i, img in enumerate(unique_images)
    ]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    assets = [r for r in results if isinstance(r, dict)]
    logger.info("Media processed", article_id=article_id, saved=len(assets))
    return assets


async def _download_and_process(
    img: dict,
    index: int,
    slug: str,
    title: str,
    body_text: str,
    semaphore: asyncio.Semaphore,
    proxy: str | None,
) -> dict | None:
    async with semaphore:
        url = img.get("url", "")
        if not url:
            return None

        try:
            image_bytes = await fetch_bytes(url, proxy=proxy, timeout=20)

            if is_tracking_pixel(image_bytes):
                return None

            mime = get_image_mime(image_bytes)
            if mime not in ("image/jpeg", "image/png", "image/webp", "image/gif"):
                return None

            filename = generate_seo_filename(slug, index)
            local_path = os.path.join(MEDIA_DIR, slug, f"original-{index + 1}")
            webp_path = os.path.join(MEDIA_DIR, slug, filename)

            os.makedirs(os.path.dirname(webp_path), exist_ok=True)
            with open(local_path, "wb") as f:
                f.write(image_bytes)

            success = optimize_to_webp(image_bytes, webp_path)
            if not success:
                return None

            alt_text = img.get("alt", "").strip() or generate_alt_text(title, body_text, index)

            return {
                "original_url": url,
                "local_path": local_path,
                "webp_path": webp_path,
                "alt_text": alt_text,
                "file_size": os.path.getsize(webp_path),
                "media_type": "image",
            }
        except Exception as e:
            logger.warning("Image download failed", url=url, error=str(e))
            return None


def _deduplicate_images(images: list[dict]) -> list[dict]:
    seen_urls = set()
    unique = []
    for img in images:
        url = img.get("url", "")
        if url and url not in seen_urls:
            seen_urls.add(url)
            unique.append(img)
    return unique


def inject_media_into_html(html: str, assets: list[dict]) -> str:
    from bs4 import BeautifulSoup
    if not assets:
        return html
    soup = BeautifulSoup(html, "lxml")
    for img_tag in soup.find_all("img"):
        original_src = img_tag.get("src", "")
        for asset in assets:
            if asset.get("original_url") == original_src:
                img_tag["src"] = asset["webp_path"]
                img_tag["alt"] = asset["alt_text"]
                img_tag["loading"] = "lazy"
                img_tag["width"] = "1200"
                break
    return str(soup)
