import asyncio
from contextlib import asynccontextmanager
from typing import AsyncGenerator
from playwright.async_api import async_playwright, Browser, BrowserContext
from .stealth import apply_stealth, random_user_agent, random_viewport
from ..utils.logger import get_logger

logger = get_logger(__name__)

_playwright = None
_browser: Browser | None = None
_semaphore: asyncio.Semaphore | None = None


async def init_browser_pool(max_concurrent: int = 5) -> None:
    global _playwright, _browser, _semaphore
    _playwright = await async_playwright().start()
    _browser = await _playwright.chromium.launch(
        headless=True,
        args=[
            "--no-sandbox",
            "--disable-blink-features=AutomationControlled",
            "--disable-dev-shm-usage",
            "--disable-accelerated-2d-canvas",
            "--no-first-run",
            "--no-zygote",
            "--disable-gpu",
            "--disable-background-networking",
            "--disable-default-apps",
            "--disable-extensions",
            "--disable-sync",
            "--disable-translate",
            "--metrics-recording-only",
            "--mute-audio",
            "--no-default-browser-check",
        ],
    )
    _semaphore = asyncio.Semaphore(max_concurrent)
    logger.info("Browser pool initialized", max_concurrent=max_concurrent)


async def close_browser_pool() -> None:
    global _playwright, _browser
    if _browser:
        await _browser.close()
        _browser = None
    if _playwright:
        await _playwright.stop()
        _playwright = None
    logger.info("Browser pool closed")


@asynccontextmanager
async def acquire_context(proxy: str | None = None) -> AsyncGenerator[BrowserContext, None]:
    if _browser is None:
        raise RuntimeError("Browser pool not initialized. Call init_browser_pool() first.")
    if _semaphore is None:
        raise RuntimeError("Semaphore not initialized.")

    async with _semaphore:
        context_options = {
            "user_agent": random_user_agent(),
            "viewport": random_viewport(),
            "extra_http_headers": {
                "Accept-Language": "en-US,en;q=0.9",
                "Accept-Encoding": "gzip, deflate, br",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Upgrade-Insecure-Requests": "1",
            },
        }
        if proxy:
            context_options["proxy"] = {"server": proxy}

        context = await _browser.new_context(**context_options)
        await apply_stealth(context)
        try:
            yield context
        finally:
            await context.close()
