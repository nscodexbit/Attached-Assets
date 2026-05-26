import asyncio
import re
import json
from urllib.parse import urlparse, quote_plus
from ..utils.http import fetch_text, check_robots_txt
from ..utils.logger import get_logger

logger = get_logger(__name__)

SKIP_DOMAINS = {
    "youtube.com", "youtu.be", "pinterest.com", "amazon.com", "amazon.co.uk",
    "twitter.com", "x.com", "facebook.com", "instagram.com", "tiktok.com",
    "reddit.com", "linkedin.com", "snapchat.com", "whatsapp.com",
    "play.google.com", "apps.apple.com", "ebay.com", "walmart.com",
    "news.google.com",
}

PREFERRED_TLDS = {".com", ".org", ".net", ".io", ".co", ".gov", ".edu"}


async def search_urls(topic: str, max_results: int = 10) -> list[str]:
    logger.info("Searching URLs for topic", topic=topic)

    # Primary: ddgs library
    urls = await _ddgs_search(topic, max_results * 2)

    if not urls:
        logger.warning("ddgs returned no results, trying Google News RSS", topic=topic)
        urls = await _google_news_rss(topic, max_results * 2)

    if not urls:
        logger.warning("All search backends failed", topic=topic)
        return []

    filtered = _filter_urls(urls)
    robots_checked = await _check_robots(filtered, max_results)

    logger.info("Search complete", topic=topic, count=len(robots_checked))
    return robots_checked[:max_results]


async def _ddgs_search(query: str, limit: int) -> list[str]:
    """Use the ddgs library (DuckDuckGo) — runs sync code in a thread executor."""
    try:
        loop = asyncio.get_event_loop()

        def _sync_search():
            from ddgs import DDGS
            with DDGS() as d:
                results = list(d.text(query, max_results=limit))
            return [r["href"] for r in results if r.get("href")]

        urls = await loop.run_in_executor(None, _sync_search)
        logger.info("ddgs search complete", query=query, count=len(urls))
        return urls
    except Exception as e:
        logger.warning("ddgs search error", error=str(e))
        return []


async def _google_news_rss(query: str, limit: int) -> list[str]:
    """
    Fetch Google News RSS and follow the redirect on each article link
    to resolve the real article URL.
    """
    try:
        encoded = quote_plus(query)
        rss_url = f"https://news.google.com/rss/search?q={encoded}&hl=en-US&gl=US&ceid=US:en"
        rss = await fetch_text(rss_url)

        items = re.findall(r"<item>(.*?)</item>", rss, re.DOTALL)
        redirect_urls: list[str] = []
        for item in items[:limit * 2]:
            m = re.search(r"<link>(https?://[^<]+)</link>", item)
            if m:
                redirect_urls.append(m.group(1))

        if not redirect_urls:
            return []

        # Resolve redirects concurrently (with a cap to avoid flooding)
        resolved = await _resolve_redirects(redirect_urls[:limit * 2])
        logger.info("Google News RSS resolved", count=len(resolved))
        return resolved[:limit]
    except Exception as e:
        logger.warning("Google News RSS error", error=str(e))
        return []


async def _resolve_redirects(urls: list[str], timeout: int = 10) -> list[str]:
    """Follow redirects to get final article URLs."""
    import aiohttp

    async def _follow(session: aiohttp.ClientSession, url: str) -> str:
        try:
            async with session.get(
                url,
                allow_redirects=True,
                timeout=aiohttp.ClientTimeout(total=timeout),
            ) as resp:
                return str(resp.url)
        except Exception:
            return ""

    connector = aiohttp.TCPConnector(limit=10, ssl=False)
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        )
    }
    async with aiohttp.ClientSession(connector=connector, headers=headers) as session:
        tasks = [_follow(session, u) for u in urls]
        results = await asyncio.gather(*tasks)

    return [r for r in results if r and r.startswith("http") and "google.com" not in r]


def _filter_urls(urls: list[str]) -> list[str]:
    filtered = []
    seen_domains: dict[str, int] = {}

    for url in urls:
        try:
            parsed = urlparse(url)
            domain = parsed.netloc.lower().replace("www.", "")

            if any(skip in domain for skip in SKIP_DOMAINS):
                continue

            if seen_domains.get(domain, 0) >= 2:
                continue

            if len(url) > 500:
                continue

            seen_domains[domain] = seen_domains.get(domain, 0) + 1
            filtered.append(url)
        except Exception:
            continue

    return filtered


async def _check_robots(urls: list[str], max_results: int) -> list[str]:
    allowed = []
    tasks = [check_robots_txt(url) for url in urls[:max_results * 3]]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    for url, result in zip(urls, results):
        if result is True or isinstance(result, Exception):
            allowed.append(url)
        if len(allowed) >= max_results:
            break

    return allowed


def extract_domain(url: str) -> str:
    try:
        parsed = urlparse(url)
        return parsed.netloc.lower().replace("www.", "")
    except Exception:
        return ""
