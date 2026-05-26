import asyncio
import random
from datetime import datetime
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from playwright.async_api import TimeoutError as PlaywrightTimeout, Error as PlaywrightError
from .pool import acquire_context
from .stealth import block_resources, simulate_human
from .scroll import scroll_article_into_view
from ..utils.logger import get_logger

logger = get_logger(__name__)

MIN_DELAY = 1.5
MAX_DELAY = 4.5
PAGE_TIMEOUT = 30_000


async def crawl_url(url: str, proxy: str | None = None) -> tuple[str | None, str | None]:
    try:
        html = await _crawl_with_retry(url, proxy)
        return html, None
    except Exception as e:
        logger.error("Crawl failed after retries", url=url, error=str(e))
        return None, str(e)


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=2, min=2, max=8),
    retry=retry_if_exception_type((PlaywrightTimeout, PlaywrightError)),
    reraise=True,
)
async def _crawl_with_retry(url: str, proxy: str | None) -> str:
    await asyncio.sleep(random.uniform(MIN_DELAY, MAX_DELAY))

    async with acquire_context(proxy=proxy) as context:
        page = await context.new_page()
        await block_resources(page)

        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=PAGE_TIMEOUT)
            await asyncio.sleep(random.uniform(0.5, 1.5))
            await simulate_human(page)
            await scroll_article_into_view(page)
            await asyncio.sleep(random.uniform(0.3, 0.8))
            html = await page.content()
            logger.info("Crawled successfully", url=url, html_length=len(html))
            return html
        finally:
            await page.close()
