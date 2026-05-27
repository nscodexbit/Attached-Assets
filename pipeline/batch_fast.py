"""
Fast batch runner — concurrent trends + concurrent URL fetching.
Uses direct aiohttp (no Playwright). Targets N finished articles.
"""
import asyncio
import time
from .config import get_config
from .utils.logger import get_logger, setup_logging
from .database import repository as db
from .database.migrations import run_migrations
from .trends.discovery import discover_trends
from .search.engine import search_urls, extract_domain
from .extractor.engine import extract_article
from .quality.scorer import score_quality
from .seo.analyzer import analyze_seo
from .refiner.engine import refine_article
from .utils.http import close_session

logger = get_logger(__name__)

FETCH_TIMEOUT = 15
MIN_WORD_COUNT = 300
MAX_CONCURRENT_TRENDS = 5     # trends processed in parallel
MAX_URLS_PER_TREND = 6        # URLs tried per trend before giving up
SEARCH_CONCURRENCY = 5        # parallel ddgs searches


async def _fetch_html(url: str) -> tuple[str | None, str | None]:
    """Direct aiohttp fetch — no Playwright, no robots check."""
    import aiohttp
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    }
    try:
        connector = aiohttp.TCPConnector(ssl=False)
        async with aiohttp.ClientSession(connector=connector, headers=headers) as session:
            async with session.get(
                url,
                timeout=aiohttp.ClientTimeout(total=FETCH_TIMEOUT),
                allow_redirects=True,
            ) as resp:
                if resp.status >= 400:
                    return None, f"HTTP {resp.status}"
                html = await resp.text(errors="replace")
                if len(html) < 500:
                    return None, "too short"
                return html, None
    except Exception as e:
        return None, str(e)[:80]


async def _ddgs_search(topic: str, limit: int) -> list[str]:
    """Run synchronous ddgs in a thread pool."""
    loop = asyncio.get_event_loop()
    def _sync():
        try:
            from ddgs import DDGS
            with DDGS() as d:
                results = list(d.text(topic, max_results=limit))
            return [r["href"] for r in results if r.get("href")]
        except Exception as e:
            logger.warning("ddgs search error", topic=topic, error=str(e))
            return []
    return await loop.run_in_executor(None, _sync)


def _filter_urls(urls: list[str]) -> list[str]:
    from urllib.parse import urlparse
    skip = {
        "youtube.com", "youtu.be", "pinterest.com", "amazon.com",
        "twitter.com", "x.com", "facebook.com", "instagram.com", "tiktok.com",
        "reddit.com", "linkedin.com", "yahoo.com",
    }
    seen: dict[str, int] = {}
    out = []
    for url in urls:
        try:
            domain = urlparse(url).netloc.lower().replace("www.", "")
            if any(s in domain for s in skip):
                continue
            if seen.get(domain, 0) >= 2:
                continue
            if len(url) > 300:
                continue
            seen[domain] = seen.get(domain, 0) + 1
            out.append(url)
        except Exception:
            continue
    return out


async def _process_url(url: str, trend_record, existing_slugs: set, semaphore: asyncio.Semaphore) -> dict | None:
    """Fetch → extract → score → refine a single URL. Returns article dict or None."""
    async with semaphore:
        domain = extract_domain(url)
        url_record = await db.save_url(trend_record.id, url, domain)
        if not url_record:
            return None

        html, err = await _fetch_html(url)
        if err or not html:
            await db.save_crawl_job(url_record.id, "failed", error=err)
            await db.update_url_status(url_record.id, "failed")
            return None

        crawl_job = await db.save_crawl_job(url_record.id, "success", raw_html=html)
        await db.update_url_status(url_record.id, "crawled")

        article = extract_article(html)
        if not article or article.get("word_count", 0) < MIN_WORD_COUNT:
            return None

        extracted = await db.save_extracted_article(
            crawl_id=crawl_job.id,
            title=article.get("title", ""),
            author=article.get("author"),
            published_date=article.get("date"),
            body_text=article.get("body_text", ""),
            body_html=article.get("body_html", ""),
            word_count=article.get("word_count", 0),
            is_landing_page=False,
            content_hash=article.get("content_hash", ""),
        )
        if not extracted:
            return None

        quality = score_quality(article)
        await db.save_quality_score(extracted.id, {
            "global_score": quality["global_score"],
            "readability": quality["readability"],
            "structure": quality["structure"],
            "semantic_rich": quality["semantic_rich"],
            "spam_score": quality["spam_score"],
            "word_count_ok": quality["word_count_ok"],
            "passed": quality["passed"],
        })

        seo = analyze_seo(article)
        await db.save_seo_score(extracted.id, {
            "global_score": seo["global_score"],
            "title_score": seo["title_score"],
            "keyword_density": seo["keyword_density"],
            "heading_score": seo["heading_score"],
            "readability": seo["readability"],
            "slug_score": seo["slug_score"],
            "passed": seo["passed"],
        })

        refined = refine_article(article, seo, existing_slugs=existing_slugs)
        await db.save_refined_article(extracted.id, refined)
        existing_slugs.add(refined["slug"])

        return {
            "article_id": extracted.id,
            "title": refined["title"],
            "slug": refined["slug"],
            "quality": quality["global_score"],
            "quality_passed": quality["passed"],
            "seo": seo["global_score"],
            "seo_passed": seo["passed"],
            "word_count": article["word_count"],
            "topic": trend_record.topic,
            "url": url,
        }


async def _process_trend(trend: dict, existing_slugs: set, url_semaphore: asyncio.Semaphore, results: list, target: int, lock: asyncio.Lock) -> None:
    """Search + process one trend — stops at first successful article."""
    topic = trend["topic"]

    try:
        trend_record = await db.save_trend(
            topic=topic,
            source=trend.get("source", "rss"),
            score=trend.get("final_score", trend.get("score", 0.5)),
            geo="US",
        )
    except Exception as e:
        logger.warning("Failed to save trend", topic=topic, error=str(e))
        return

    # Search concurrently (ddgs runs in thread)
    urls = await _ddgs_search(topic, MAX_URLS_PER_TREND * 2)
    urls = _filter_urls(urls)[:MAX_URLS_PER_TREND]

    if not urls:
        logger.warning("No URLs found", topic=topic)
        return

    # Try URLs one at a time for this trend (we only need 1 good article per trend)
    for url in urls:
        async with lock:
            if len(results) >= target:
                return

        result = await _process_url(url, trend_record, existing_slugs, url_semaphore)

        if result:
            async with lock:
                if len(results) < target:
                    results.append(result)
                    n = len(results)
                    q_icon = "✓" if result["quality_passed"] else "~"
                    s_icon = "✓" if result["seo_passed"] else "~"
                    print(
                        f"  [{n:2d}/{target}] Q:{result['quality']:.0f}{q_icon} "
                        f"SEO:{result['seo']:.0f}{s_icon} "
                        f"({result['word_count']}w) {result['title'][:50]}"
                    )
            return  # one good article per trend


async def run_fast_batch(target: int = 10, max_trends: int = 25) -> list[dict]:
    config = get_config()
    setup_logging(config.logs_dir)
    db.init_db(config.pipeline_db_url)
    await run_migrations(config.pipeline_db_url)

    existing_slugs = await db.get_published_slugs()
    results: list[dict] = []
    lock = asyncio.Lock()

    print(f"\n{'─'*62}")
    print(f"  Fast Batch Pipeline  |  target: {target} articles")
    print(f"  Concurrency: {MAX_CONCURRENT_TRENDS} trends × {MAX_URLS_PER_TREND} URLs")
    print(f"{'─'*62}")

    # ── 1. Discover trends ─────────────────────────────────────────────────
    print("▸ Discovering trending topics…")
    t0 = time.monotonic()
    try:
        trends = await discover_trends()
    except Exception as e:
        trends = []
        logger.warning("Trend discovery error", error=str(e))

    if not trends:
        print("  [!] Using fallback topics")
        trends = [
            {"topic": t, "source": "fallback", "final_score": 0.8}
            for t in [
                "artificial intelligence agents 2025",
                "climate change renewable energy solutions",
                "Python programming best practices 2025",
                "electric vehicles charging infrastructure",
                "remote work productivity tips",
                "machine learning tutorial beginners",
                "cybersecurity threats ransomware",
                "healthy eating nutrition science",
                "space exploration Mars missions",
                "quantum computing breakthroughs",
                "mental health mindfulness apps",
                "cryptocurrency blockchain technology",
                "autonomous vehicles self-driving cars",
                "gene editing CRISPR medicine",
                "5G network technology applications",
            ]
        ]

    print(f"  ✓ {len(trends)} trends ({time.monotonic()-t0:.1f}s)")

    # ── 2. Search all trends in parallel ───────────────────────────────────
    print(f"▸ Searching URLs for {min(max_trends, len(trends))} trends (parallel)…")
    t1 = time.monotonic()

    # Pre-search all topics concurrently so URL results are ready
    search_semaphore = asyncio.Semaphore(SEARCH_CONCURRENCY)

    async def _search_one(trend):
        async with search_semaphore:
            topic = trend["topic"]
            urls = await _ddgs_search(topic, MAX_URLS_PER_TREND * 2)
            return topic, _filter_urls(urls)[:MAX_URLS_PER_TREND]

    search_tasks = [_search_one(t) for t in trends[:max_trends]]
    search_results = await asyncio.gather(*search_tasks)
    url_map = {topic: urls for topic, urls in search_results if urls}
    print(f"  ✓ {len(url_map)}/{len(search_tasks)} trends have URLs ({time.monotonic()-t1:.1f}s)")

    # ── 3. Process URLs concurrently ───────────────────────────────────────
    print(f"▸ Fetching, extracting, scoring articles…\n")
    url_semaphore = asyncio.Semaphore(MAX_CONCURRENT_TRENDS)

    async def _process_with_urls(trend):
        topic = trend["topic"]
        urls = url_map.get(topic, [])
        if not urls:
            return

        try:
            trend_record = await db.save_trend(
                topic=topic,
                source=trend.get("source", "rss"),
                score=trend.get("final_score", trend.get("score", 0.5)),
                geo="US",
            )
        except Exception:
            return

        for url in urls:
            async with lock:
                if len(results) >= target:
                    return

            result = await _process_url(url, trend_record, existing_slugs, url_semaphore)
            if result:
                async with lock:
                    if len(results) < target:
                        results.append(result)
                        n = len(results)
                        q_icon = "✓" if result["quality_passed"] else "~"
                        s_icon = "✓" if result["seo_passed"] else "~"
                        print(
                            f"  [{n:2d}/{target}] Q:{result['quality']:.0f}{q_icon} "
                            f"SEO:{result['seo']:.0f}{s_icon} "
                            f"({result['word_count']:,}w) {result['title'][:50]}"
                        )
                return

    process_tasks = [_process_with_urls(t) for t in trends[:max_trends]]
    await asyncio.gather(*process_tasks)

    await close_session()

    elapsed = time.monotonic() - t0
    print(f"\n{'─'*62}")
    print(f"  Done — {len(results)}/{target} articles  ({elapsed:.0f}s total)")
    print(f"{'─'*62}\n")
    return results
