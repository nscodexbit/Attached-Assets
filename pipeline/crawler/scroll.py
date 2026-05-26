import asyncio
import random
from playwright.async_api import Page


async def scroll_to_load(page: Page, max_scrolls: int = 5, pause: float = 1.0) -> None:
    for _ in range(max_scrolls):
        prev_height = await page.evaluate("document.body.scrollHeight")
        await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        await asyncio.sleep(pause + random.uniform(0.2, 0.8))
        new_height = await page.evaluate("document.body.scrollHeight")
        if new_height == prev_height:
            break


async def scroll_article_into_view(page: Page) -> None:
    viewport_height = await page.evaluate("window.innerHeight")
    total_height = await page.evaluate("document.body.scrollHeight")
    scroll_steps = max(1, total_height // viewport_height)

    for step in range(scroll_steps):
        scroll_y = step * viewport_height
        await page.evaluate(f"window.scrollTo(0, {scroll_y})")
        await asyncio.sleep(random.uniform(0.1, 0.3))

    await page.evaluate("window.scrollTo(0, 0)")
