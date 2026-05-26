import asyncio
import time
from datetime import datetime
from .config import get_config
from .utils.logger import get_logger, setup_logging
from .database import repository as db
from .database.migrations import run_migrations
from .trends.discovery import discover_trends
from .search.engine import search_urls, extract_domain
from .crawler.engine import crawl_url
from .crawler.pool import init_browser_pool, close_browser_pool
from .extractor.engine import extract_article
from .quality.scorer import score_quality
from .seo.analyzer import analyze_seo
from .refiner.engine import refine_article
from .media.downloader import process_article_media, inject_media_into_html
from .publisher.blogger import BloggerPublisher

logger = get_logger(__name__)

MIN_HOURS_BETWEEN_POSTS = 6
MAX_POSTS_PER_DAY = 4


async def run_pipeline(preview_mode: bool = False) -> None:
    config = get_config()
    setup_logging(config.logs_dir)
    db.init_db(config.pipeline_db_url)
    await run_migrations(config.pipeline_db_url)

    logger.info("Pipeline run started", timestamp=datetime.utcnow().isoformat(), preview_mode=preview_mode)
    start_time = time.monotonic()

    publisher = BloggerPublisher(
        client_id=config.blogger_client_id,
        client_secret=config.blogger_client_secret,
        blog_id=config.blogger_blog_id,
        token_file=config.token_file,
    ) if config.blogger_client_id else None

    existing_slugs = await db.get_published_slugs()

    try:
        trends = await discover_trends()
        logger.info("Trends discovered", count=len(trends))

        for trend in trends:
            trend_record = await db.save_trend(
                topic=trend["topic"],
                source=trend.get("source", "unknown"),
                score=trend.get("final_score", trend.get("score", 0.5)),
                geo=config.geo_target,
            )
            await _process_trend(trend_record, config, publisher, existing_slugs, preview_mode=preview_mode)
            await db.update_trend_status(trend_record.id, "done")

    except Exception as e:
        logger.error("Pipeline top-level error", error=str(e), exc_info=True)
    finally:
        elapsed = time.monotonic() - start_time
        logger.info("Pipeline run finished", elapsed_seconds=round(elapsed, 2))


async def _process_trend(trend, config, publisher, existing_slugs: set, preview_mode: bool = False) -> None:
    logger.info("Processing trend", topic=trend.topic, trend_id=trend.id)
    await db.update_trend_status(trend.id, "processing")

    try:
        urls = await search_urls(trend.topic, max_results=config.max_urls_per_trend)
        if not urls:
            logger.info("No URLs found for trend", topic=trend.topic)
            return

        for url in urls:
            domain = extract_domain(url)
            url_record = await db.save_url(trend.id, url, domain)
            if not url_record:
                continue

            await _process_url(url_record, config, publisher, existing_slugs, preview_mode=preview_mode)

    except Exception as e:
        await db.log_failure("trend", trend.id, e)
        logger.error("Trend processing failed", topic=trend.topic, error=str(e))


async def _process_url(url_record, config, publisher, existing_slugs: set, preview_mode: bool = False) -> None:
    url = url_record.url
    logger.info("Processing URL", url=url, url_id=url_record.id)
    await db.update_url_status(url_record.id, "processing")

    try:
        await init_browser_pool(config.max_concurrent_crawlers)
        html, error = await crawl_url(url, proxy=config.proxy_url or None)
        await close_browser_pool()

        if error or not html:
            await db.save_crawl_job(url_record.id, "failed", error=error)
            await db.update_url_status(url_record.id, "failed")
            return

        crawl_job = await db.save_crawl_job(url_record.id, "success", raw_html=html)
        await db.update_url_status(url_record.id, "crawled")

        article = extract_article(html)
        if not article:
            logger.info("Extraction returned no usable article", url=url)
            return

        extracted = await db.save_extracted_article(
            crawl_id=crawl_job.id,
            title=article.get("title", ""),
            author=article.get("author"),
            published_date=article.get("date"),
            body_text=article.get("body_text", ""),
            body_html=article.get("body_html", ""),
            word_count=article.get("word_count", 0),
            is_landing_page=article.get("is_landing_page", False),
            content_hash=article.get("content_hash", ""),
        )
        if not extracted:
            return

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

        if not quality["passed"]:
            if quality.get("review_queue"):
                logger.info("Article in review queue", url=url, score=quality["global_score"])
            else:
                logger.info("Article rejected by quality scorer", url=url, score=quality["global_score"])
            return

        seo_data = analyze_seo(article)
        await db.save_seo_score(extracted.id, {
            "global_score": seo_data["global_score"],
            "title_score": seo_data["title_score"],
            "keyword_density": seo_data["keyword_density"],
            "heading_score": seo_data["heading_score"],
            "readability": seo_data["readability"],
            "slug_score": seo_data["slug_score"],
            "passed": seo_data["passed"],
        })

        if not seo_data["passed"]:
            logger.info("Article rejected by SEO analyzer", url=url, score=seo_data["global_score"])
            return

        refined = refine_article(article, seo_data, existing_slugs=existing_slugs)
        refined_record = await db.save_refined_article(extracted.id, refined)
        existing_slugs.add(refined["slug"])

        media_assets = await process_article_media(article, refined, extracted.id, proxy=config.proxy_url or None)
        for asset in media_assets:
            await db.save_media_asset(extracted.id, asset)

        if media_assets:
            refined["body_html"] = inject_media_into_html(refined["body_html"], media_assets)

        # ── Preview gate ────────────────────────────────────────────────────
        if preview_mode:
            approved_status = await _preview_gate(
                article=article,
                refined=refined,
                quality=quality,
                seo_data=seo_data,
                publisher=publisher,
                extracted_id=extracted.id,
                source_url=url,
            )
            if approved_status is None:
                logger.info("Article discarded in preview", title=refined.get("title", "")[:60])
                return
            publish_status = approved_status
        else:
            publish_status = "LIVE"
        # ────────────────────────────────────────────────────────────────────

        if publisher and config.blogger_client_id:
            try:
                result = await publisher.publish(refined, status=publish_status)
                await db.save_publish_history(
                    refined_record.id,
                    blogger_post_id=result["blogger_post_id"],
                    blog_url=result["blog_url"],
                    status=result["status"],
                )
                logger.info(
                    "Article published",
                    url=result.get("blog_url"),
                    title=refined.get("title", "")[:60],
                )
                await asyncio.sleep(MIN_HOURS_BETWEEN_POSTS * 3600)
            except Exception as e:
                await db.log_failure("publish", refined_record.id, e)
                logger.error("Publish failed", url=url, error=str(e))
        else:
            logger.info(
                "Blogger not configured — article refined and saved to DB",
                title=refined.get("title", "")[:60],
                slug=refined.get("slug"),
            )

        await db.update_url_status(url_record.id, "done")

    except Exception as e:
        await db.log_failure("crawl", url_record.id, e)
        await db.update_url_status(url_record.id, "failed")
        logger.error("URL processing failed", url=url, error=str(e), exc_info=True)


async def _preview_gate(
    article: dict,
    refined: dict,
    quality: dict,
    seo_data: dict,
    publisher,
    extracted_id: int,
    source_url: str,
) -> str | None:
    """
    Open a browser preview and block until the user takes an action.
    Returns "LIVE", "DRAFT", or None (discard).
    """
    from .preview.server import build_preview_html, start_preview_server

    article_data = {
        "id": extracted_id,
        "title": article.get("title", ""),
        "author": article.get("author"),
        "published_date": article.get("date"),
        "body_html": article.get("body_html", ""),
        "word_count": article.get("word_count", 0),
        "source_url": source_url,
    }
    quality_data = {
        "global_score": quality.get("global_score", 0),
        "readability": quality.get("readability", 0),
        "structure": quality.get("structure", 0),
        "semantic_rich": quality.get("semantic_rich", 0),
        "spam_score": quality.get("spam_score", 0),
        "word_count_ok": quality.get("word_count_ok", False),
        "passed": quality.get("passed", False),
    }
    seo_scores = {
        "global_score": seo_data.get("global_score", 0),
        "title_score": seo_data.get("title_score", 0),
        "keyword_density": seo_data.get("keyword_density", 0),
        "heading_score": seo_data.get("heading_score", 0),
        "readability": seo_data.get("readability", 0),
        "slug_score": seo_data.get("slug_score", 0),
        "passed": seo_data.get("passed", False),
    }

    html = build_preview_html(article_data, refined, quality_data, seo_scores)

    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(
        None,
        lambda: start_preview_server(
            html=html,
            article_id=extracted_id,
            publisher=None,
            refined_data=refined,
            port=7777,
            open_browser=True,
        ),
    )

    action = result.get("action")
    if action == "discarded":
        return None
    if action == "draft" or result.get("status") == "DRAFT":
        return "DRAFT"
    return "LIVE"
