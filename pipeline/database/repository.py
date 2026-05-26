import traceback
from datetime import datetime
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy import select, update
from .models import (
    Base, Trend, Url, CrawlJob, ExtractedArticle,
    QualityScore, SeoScore, RefinedArticle, MediaAsset,
    PublishHistory, Failure,
)
from ..utils.logger import get_logger

logger = get_logger(__name__)

_engine = None
_session_factory = None


def init_db(database_url: str) -> None:
    global _engine, _session_factory
    kwargs: dict = {"echo": False}
    if database_url.startswith("sqlite"):
        from sqlalchemy.pool import NullPool
        kwargs["poolclass"] = NullPool
    _engine = create_async_engine(database_url, **kwargs)
    _session_factory = async_sessionmaker(_engine, expire_on_commit=False)


def get_session() -> AsyncSession:
    if _session_factory is None:
        raise RuntimeError("Database not initialized. Call init_db() first.")
    return _session_factory()


async def save_trend(topic: str, source: str, score: float, geo: str) -> Trend:
    async with get_session() as session:
        trend = Trend(topic=topic, source=source, score=score, geo=geo)
        session.add(trend)
        await session.commit()
        await session.refresh(trend)
        return trend


async def get_pending_trends(limit: int = 15) -> list[Trend]:
    async with get_session() as session:
        result = await session.execute(
            select(Trend).where(Trend.status == "pending").order_by(Trend.score.desc()).limit(limit)
        )
        return list(result.scalars().all())


async def update_trend_status(trend_id: int, status: str) -> None:
    async with get_session() as session:
        await session.execute(
            update(Trend).where(Trend.id == trend_id).values(status=status)
        )
        await session.commit()


async def save_url(trend_id: int, url: str, domain: str) -> Optional[Url]:
    async with get_session() as session:
        existing = await session.execute(select(Url).where(Url.url == url))
        if existing.scalar_one_or_none():
            return None
        url_obj = Url(trend_id=trend_id, url=url, domain=domain)
        session.add(url_obj)
        await session.commit()
        await session.refresh(url_obj)
        return url_obj


async def get_pending_urls(limit: int = 50) -> list[Url]:
    async with get_session() as session:
        result = await session.execute(
            select(Url).where(Url.status == "pending").order_by(Url.priority.desc()).limit(limit)
        )
        return list(result.scalars().all())


async def update_url_status(url_id: int, status: str) -> None:
    async with get_session() as session:
        await session.execute(
            update(Url).where(Url.id == url_id).values(status=status)
        )
        await session.commit()


async def save_crawl_job(url_id: int, status: str, raw_html: Optional[str] = None, error: Optional[str] = None) -> CrawlJob:
    async with get_session() as session:
        job = CrawlJob(
            url_id=url_id,
            status=status,
            raw_html=raw_html,
            crawled_at=datetime.utcnow(),
            error=error,
        )
        session.add(job)
        await session.commit()
        await session.refresh(job)
        return job


async def save_extracted_article(
    crawl_id: int,
    title: str,
    author: Optional[str],
    published_date: Optional[str],
    body_text: str,
    body_html: str,
    word_count: int,
    is_landing_page: bool,
    content_hash: str,
) -> Optional[ExtractedArticle]:
    async with get_session() as session:
        existing = await session.execute(
            select(ExtractedArticle).where(ExtractedArticle.content_hash == content_hash)
        )
        if existing.scalar_one_or_none():
            logger.info("Duplicate content hash, skipping", content_hash=content_hash)
            return None
        article = ExtractedArticle(
            crawl_id=crawl_id,
            title=title,
            author=author,
            published_date=published_date,
            body_text=body_text,
            body_html=body_html,
            word_count=word_count,
            is_landing_page=is_landing_page,
            content_hash=content_hash,
        )
        session.add(article)
        await session.commit()
        await session.refresh(article)
        return article


async def save_quality_score(article_id: int, scores: dict) -> QualityScore:
    async with get_session() as session:
        qs = QualityScore(article_id=article_id, **scores)
        session.add(qs)
        await session.commit()
        await session.refresh(qs)
        return qs


async def save_seo_score(article_id: int, scores: dict) -> SeoScore:
    async with get_session() as session:
        ss = SeoScore(article_id=article_id, **scores)
        session.add(ss)
        await session.commit()
        await session.refresh(ss)
        return ss


async def save_refined_article(article_id: int, data: dict) -> RefinedArticle:
    async with get_session() as session:
        ra = RefinedArticle(article_id=article_id, **data)
        session.add(ra)
        await session.commit()
        await session.refresh(ra)
        return ra


async def save_media_asset(article_id: int, data: dict) -> MediaAsset:
    async with get_session() as session:
        ma = MediaAsset(article_id=article_id, **data)
        session.add(ma)
        await session.commit()
        await session.refresh(ma)
        return ma


async def save_publish_history(refined_id: int, blogger_post_id: str, blog_url: str, status: str) -> PublishHistory:
    async with get_session() as session:
        ph = PublishHistory(
            refined_id=refined_id,
            blogger_post_id=blogger_post_id,
            blog_url=blog_url,
            status=status,
            published_at=datetime.utcnow() if status == "published" else None,
        )
        session.add(ph)
        await session.commit()
        await session.refresh(ph)
        return ph


async def is_title_published(title_hash: str) -> bool:
    async with get_session() as session:
        result = await session.execute(
            select(PublishHistory).join(RefinedArticle).where(
                RefinedArticle.slug == title_hash
            )
        )
        return result.scalar_one_or_none() is not None


async def get_published_slugs() -> set[str]:
    async with get_session() as session:
        result = await session.execute(select(RefinedArticle.slug))
        return {row[0] for row in result.all() if row[0]}


async def log_failure(stage: str, reference_id: Optional[int], error: Exception) -> None:
    async with get_session() as session:
        failure = Failure(
            stage=stage,
            reference_id=reference_id,
            error_type=type(error).__name__,
            message=str(error),
            traceback=traceback.format_exc(),
        )
        session.add(failure)
        await session.commit()


async def get_failures(stage: Optional[str] = None, limit: int = 50) -> list[Failure]:
    async with get_session() as session:
        q = select(Failure).order_by(Failure.failed_at.desc()).limit(limit)
        if stage:
            q = q.where(Failure.stage == stage)
        result = await session.execute(q)
        return list(result.scalars().all())


async def get_db_stats() -> dict:
    async with get_session() as session:
        stats = {}
        for model, name in [
            (Trend, "trends"), (Url, "urls"), (CrawlJob, "crawl_jobs"),
            (ExtractedArticle, "articles"), (RefinedArticle, "refined"),
            (PublishHistory, "published"), (Failure, "failures"),
        ]:
            result = await session.execute(select(model))
            stats[name] = len(result.scalars().all())
        return stats
