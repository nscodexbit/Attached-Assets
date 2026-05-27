"""
Standalone dashboard server entry point.
Binds the port immediately (so the workflow health check passes), then loads
articles from the DB in a background thread.

Usage:
  PORT=8000 python3 -m pipeline.dashboard_server
"""
import asyncio
import os
import threading
from http.server import HTTPServer

from .config import get_config
from .utils.logger import setup_logging, get_logger
from .database import repository as db
from .database.migrations import run_migrations
from .preview.server import build_preview_html
from .preview.dashboard import _DashHandler

logger = get_logger(__name__)


async def _load_articles():
    from sqlalchemy import select
    from .database.models import (
        ExtractedArticle, RefinedArticle, QualityScore, SeoScore, Url, CrawlJob,
    )

    articles: list[dict] = []
    article_html: dict[int, str] = {}

    async with db.get_session() as session:
        refined_list = (
            await session.execute(
                select(RefinedArticle).order_by(RefinedArticle.id.desc())
            )
        ).scalars().all()

        for ref in refined_list:
            aid = ref.article_id
            art = (
                await session.execute(
                    select(ExtractedArticle).where(ExtractedArticle.id == aid)
                )
            ).scalar_one_or_none()
            q = (
                await session.execute(
                    select(QualityScore)
                    .where(QualityScore.article_id == aid)
                    .order_by(QualityScore.id.desc())
                    .limit(1)
                )
            ).scalar_one_or_none()
            s = (
                await session.execute(
                    select(SeoScore)
                    .where(SeoScore.article_id == aid)
                    .order_by(SeoScore.id.desc())
                    .limit(1)
                )
            ).scalar_one_or_none()

            if not art:
                continue

            q_score = q.global_score if q else 0.0
            s_score = s.global_score if s else 0.0
            q_passed = bool(q.passed) if q else False
            s_passed = bool(s.passed) if s else False

            source_url = ""
            if art.crawl_id:
                cj = (
                    await session.execute(
                        select(CrawlJob).where(CrawlJob.id == art.crawl_id)
                    )
                ).scalar_one_or_none()
                if cj and cj.url_id:
                    u = (
                        await session.execute(
                            select(Url).where(Url.id == cj.url_id)
                        )
                    ).scalar_one_or_none()
                    if u:
                        source_url = u.url

            articles.append({
                "article_id": aid,
                "title": ref.title or art.title or "Untitled",
                "slug": ref.slug or "",
                "quality": q_score,
                "quality_passed": q_passed,
                "seo": s_score,
                "seo_passed": s_passed,
                "word_count": art.word_count or 0,
                "topic": "",
                "url": source_url,
            })

            article_html[aid] = build_preview_html(
                {
                    "id": art.id, "title": art.title, "author": art.author,
                    "published_date": art.published_date,
                    "body_html": art.body_html, "word_count": art.word_count,
                    "source_url": source_url,
                },
                {
                    "title": ref.title, "body_html": ref.body_html,
                    "meta_description": ref.meta_description,
                    "slug": ref.slug, "labels": ref.labels,
                },
                {
                    "global_score": q_score,
                    "readability": q.readability if q else 0,
                    "structure": q.structure if q else 0,
                    "semantic_rich": q.semantic_rich if q else 0,
                    "spam_score": q.spam_score if q else 0,
                    "word_count_ok": q.word_count_ok if q else False,
                    "passed": q_passed,
                },
                {
                    "global_score": s_score,
                    "title_score": s.title_score if s else 0,
                    "keyword_density": s.keyword_density if s else 0,
                    "heading_score": s.heading_score if s else 0,
                    "readability": s.readability if s else 0,
                    "slug_score": s.slug_score if s else 0,
                    "passed": s_passed,
                },
            )

    return articles, article_html


def _load_in_background(server: HTTPServer) -> None:
    """Load articles from DB then push them into the handler class."""
    config = get_config()
    db.init_db(config.pipeline_db_url)
    asyncio.run(run_migrations(config.pipeline_db_url))
    articles, article_html = asyncio.run(_load_articles())
    _DashHandler.articles = articles
    _DashHandler.article_html_cache = article_html
    logger.info("Articles loaded into dashboard", count=len(articles))
    print(f"  ✓ {len(articles)} articles loaded", flush=True)


def main():
    port = int(os.environ.get("PORT", 8000))
    config = get_config()
    setup_logging(config.logs_dir)

    # ── Start serving immediately so the workflow port-check passes ──────────
    _DashHandler.articles = []
    _DashHandler.article_html_cache = {}

    server = HTTPServer(("0.0.0.0", port), _DashHandler)
    print(f"Dashboard server bound to 0.0.0.0:{port}", flush=True)
    logger.info("Dashboard server starting", port=port)

    # ── Load articles in background — UI shows "loading" until ready ─────────
    t = threading.Thread(target=_load_in_background, args=(server,), daemon=True)
    t.start()

    print(f"Dashboard ready at port {port} — loading articles in background…", flush=True)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        logger.info("Dashboard stopped")


if __name__ == "__main__":
    main()
