import asyncio
import re
from urllib.parse import urlparse, quote_plus
from ..utils.http import fetch_text, check_robots_txt
from ..utils.logger import get_logger

logger = get_logger(__name__)

SKIP_DOMAINS = {
    "youtube.com", "youtu.be", "pinterest.com", "amazon.com", "amazon.co.uk",
    "twitter.com", "x.com", "facebook.com", "instagram.com", "tiktok.com",
    "reddit.com", "linkedin.com", "snapchat.com", "whatsapp.com",
    "play.google.com", "apps.apple.com", "ebay.com", "walmart.com",
}

PREFERRED_TLDS = {".com", ".org", ".net", ".io", ".co", ".gov", ".edu"}


async def search_urls(topic: str, max_results: int = 10) -> list[str]:
    logger.info("Searching URLs for topic", topic=topic)

    urls = await _duckduckgo_search(topic, max_results * 2)

    if not urls:
        logger.warning("DuckDuckGo returned no results, trying fallback", topic=topic)
        urls = await _searxng_search(topic, max_results * 2)

    filtered = _filter_urls(urls)
    robots_checked = await _check_robots(filtered, max_results)

    logger.info("Search complete", topic=topic, count=len(robots_checked))
    return robots_checked[:max_results]


async def _duckduckgo_search(query: str, limit: int) -> list[str]:
    try:
        encoded = quote_plus(query)
        search_url = f"https://html.duckduckgo.com/html/?q={encoded}&kl=us-en"
        html = await fetch_text(search_url, headers={"Accept": "text/html"})

        urls = re.findall(r'href="(https?://[^"]+)"', html)
        clean_urls = []
        for url in urls:
            if "duckduckgo.com" not in url and url.startswith("http"):
                url = _clean_redirect_url(url)
                if url:
                    clean_urls.append(url)

        return list(dict.fromkeys(clean_urls))[:limit]
    except Exception as e:
        logger.warning("DuckDuckGo search error", error=str(e))
        return []


async def _searxng_search(query: str, limit: int) -> list[str]:
    try:
        encoded = quote_plus(query)
        searxng_url = f"https://searx.be/search?q={encoded}&format=html&language=en"
        html = await fetch_text(searxng_url, headers={"Accept": "text/html"})
        urls = re.findall(r'href="(https?://[^"]+)"', html)
        clean_urls = [u for u in urls if "searx" not in u and u.startswith("http")]
        return list(dict.fromkeys(clean_urls))[:limit]
    except Exception as e:
        logger.warning("SearXNG search error", error=str(e))
        return []


def _clean_redirect_url(url: str) -> str:
    uddg_match = re.search(r"uddg=(https?[^&]+)", url)
    if uddg_match:
        from urllib.parse import unquote
        return unquote(uddg_match.group(1))
    return url if url.startswith("http") else ""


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

            tld = "." + domain.split(".")[-1] if "." in domain else ""
            if not any(url.endswith(ext) or tld in PREFERRED_TLDS for ext in ["", "/"]):
                pass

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
