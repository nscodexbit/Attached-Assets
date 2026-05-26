import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import typer
from typing import Optional
from rich.console import Console
from rich.table import Table

app = typer.Typer(
    name="pipeline",
    help="Autonomous Trend-to-Publish Pipeline",
    add_completion=False,
)
pipeline_app = typer.Typer(help="Pipeline commands")
scheduler_app = typer.Typer(help="Scheduler commands")
trends_app = typer.Typer(help="Trend commands")
crawl_app = typer.Typer(help="Crawler commands")
extract_app = typer.Typer(help="Extractor commands")
quality_app = typer.Typer(help="Quality commands")
seo_app = typer.Typer(help="SEO commands")
publish_app = typer.Typer(help="Publisher commands")
db_app = typer.Typer(help="Database commands")
failures_app = typer.Typer(help="Failure commands")
cache_app = typer.Typer(help="Cache commands")

app.add_typer(pipeline_app, name="pipeline")
app.add_typer(scheduler_app, name="scheduler")
app.add_typer(trends_app, name="trends")
app.add_typer(crawl_app, name="crawl")
app.add_typer(extract_app, name="extract")
app.add_typer(quality_app, name="quality")
app.add_typer(seo_app, name="seo")
app.add_typer(publish_app, name="publish")
app.add_typer(db_app, name="db")
app.add_typer(failures_app, name="failures")
app.add_typer(cache_app, name="cache")

console = Console()


def _init():
    from pipeline.config import get_config
    from pipeline.utils.logger import setup_logging
    from pipeline.database import repository as db_repo
    config = get_config()
    setup_logging(config.logs_dir)
    db_repo.init_db(config.pipeline_db_url)
    return config, db_repo


# ─── Pipeline ────────────────────────────────────────────────────────────────

@pipeline_app.command("run")
def pipeline_run():
    """Run full pipeline once immediately."""
    _init()
    from pipeline.pipeline import run_pipeline
    console.print("[bold green]Starting pipeline run...[/bold green]")
    asyncio.run(run_pipeline())
    console.print("[bold green]Pipeline run complete.[/bold green]")


# ─── Scheduler ───────────────────────────────────────────────────────────────

@scheduler_app.command("start")
def scheduler_start(
    interval_hours: int = typer.Option(6, "--interval-hours", help="Hours between runs"),
):
    """Start 24/7 scheduler (blocks forever)."""
    _init()
    from pipeline.pipeline import run_pipeline
    from pipeline.scheduler.runner import start_scheduler
    console.print(f"[bold cyan]Starting scheduler — interval: {interval_hours}h[/bold cyan]")
    asyncio.run(start_scheduler(run_pipeline, interval_hours=interval_hours))


# ─── Trends ──────────────────────────────────────────────────────────────────

@trends_app.command("fetch")
def trends_fetch(
    geo: str = typer.Option("US", "--geo"),
    limit: int = typer.Option(20, "--limit"),
):
    """Fetch trending topics from all sources."""
    _init()
    from pipeline.trends.discovery import discover_trends

    async def _run():
        topics = await discover_trends()
        table = Table(title="Trending Topics", show_lines=True)
        table.add_column("Score", style="cyan", width=8)
        table.add_column("Source", style="magenta", width=10)
        table.add_column("Topic")
        for t in topics[:limit]:
            table.add_row(
                str(round(t.get("final_score", t.get("score", 0)), 3)),
                t.get("source", "?"),
                t["topic"],
            )
        console.print(table)

    asyncio.run(_run())


# ─── Crawl ───────────────────────────────────────────────────────────────────

@crawl_app.command("run")
def crawl_run(url: str = typer.Option(..., "--url", help="URL to crawl")):
    """Crawl a single URL and show raw HTML length."""
    config, db_repo = _init()
    from pipeline.crawler.pool import init_browser_pool, close_browser_pool
    from pipeline.crawler.engine import crawl_url

    async def _run():
        await init_browser_pool(1)
        html, error = await crawl_url(url, proxy=config.proxy_url or None)
        await close_browser_pool()
        if error:
            console.print(f"[red]Crawl failed: {error}[/red]")
        else:
            console.print(f"[green]Success! HTML length: {len(html):,} chars[/green]")

    asyncio.run(_run())


# ─── Extract ─────────────────────────────────────────────────────────────────

@extract_app.command("process")
def extract_process(crawl_id: int = typer.Option(..., "--crawl-id")):
    """Extract article from a crawl job."""
    config, db_repo = _init()
    from pipeline.extractor.engine import extract_article
    from sqlalchemy import select
    from pipeline.database.models import CrawlJob

    async def _run():
        async with db_repo.get_session() as session:
            result = await session.execute(select(CrawlJob).where(CrawlJob.id == crawl_id))
            job = result.scalar_one_or_none()
            if not job:
                console.print(f"[red]CrawlJob {crawl_id} not found[/red]")
                return
            article = extract_article(job.raw_html or "")
            if article:
                console.print(f"[green]Extracted: {article.get('title', 'Untitled')}[/green]")
                console.print(f"  Word count: {article.get('word_count', 0)}")
                console.print(f"  Layer: {article.get('_layer', '?')}")
            else:
                console.print("[red]Extraction failed[/red]")

    asyncio.run(_run())


# ─── Quality ─────────────────────────────────────────────────────────────────

@quality_app.command("analyze")
def quality_analyze(article_id: int = typer.Option(..., "--article-id")):
    """Score quality for an extracted article."""
    config, db_repo = _init()
    from pipeline.quality.scorer import score_quality
    from sqlalchemy import select
    from pipeline.database.models import ExtractedArticle

    async def _run():
        async with db_repo.get_session() as session:
            result = await session.execute(select(ExtractedArticle).where(ExtractedArticle.id == article_id))
            art = result.scalar_one_or_none()
            if not art:
                console.print(f"[red]Article {article_id} not found[/red]")
                return
            scores = score_quality({"body_text": art.body_text, "body_html": art.body_html,
                                     "word_count": art.word_count, "headings": []})
            table = Table(title=f"Quality Score — Article {article_id}")
            table.add_column("Signal")
            table.add_column("Score", justify="right")
            for k, v in scores.items():
                style = "green" if k == "passed" and v else "red" if k == "passed" else "white"
                table.add_row(k, str(v), style=style)
            console.print(table)

    asyncio.run(_run())


# ─── SEO ─────────────────────────────────────────────────────────────────────

@seo_app.command("analyze")
def seo_analyze(article_id: int = typer.Option(..., "--article-id")):
    """Analyze SEO for an extracted article."""
    config, db_repo = _init()
    from pipeline.seo.analyzer import analyze_seo
    from sqlalchemy import select
    from pipeline.database.models import ExtractedArticle

    async def _run():
        async with db_repo.get_session() as session:
            result = await session.execute(select(ExtractedArticle).where(ExtractedArticle.id == article_id))
            art = result.scalar_one_or_none()
            if not art:
                console.print(f"[red]Article {article_id} not found[/red]")
                return
            seo = analyze_seo({"title": art.title, "body_text": art.body_text,
                                "body_html": art.body_html, "headings": [], "images": []})
            table = Table(title=f"SEO Score — Article {article_id}")
            table.add_column("Signal")
            table.add_column("Value", justify="right")
            for k, v in seo.items():
                table.add_row(k, str(v))
            console.print(table)

    asyncio.run(_run())


# ─── Publish ─────────────────────────────────────────────────────────────────

@publish_app.command("blogger")
def publish_blogger(
    article_id: int = typer.Option(..., "--article-id"),
    draft: bool = typer.Option(False, "--draft", is_flag=True),
):
    """Publish a refined article to Blogger."""
    config, db_repo = _init()
    from pipeline.publisher.blogger import BloggerPublisher
    from sqlalchemy import select
    from pipeline.database.models import RefinedArticle

    async def _run():
        async with db_repo.get_session() as session:
            result = await session.execute(
                select(RefinedArticle).where(RefinedArticle.article_id == article_id)
            )
            refined_record = result.scalar_one_or_none()
            if not refined_record:
                console.print(f"[red]No refined article for article_id {article_id}[/red]")
                return

            refined = {
                "title": refined_record.title,
                "body_html": refined_record.body_html,
                "meta_description": refined_record.meta_description,
                "slug": refined_record.slug,
                "labels": refined_record.labels,
            }
            publisher = BloggerPublisher(
                client_id=config.blogger_client_id,
                client_secret=config.blogger_client_secret,
                blog_id=config.blogger_blog_id,
                token_file=config.token_file,
            )
            status = "DRAFT" if draft else "LIVE"
            result_pub = await publisher.publish(refined, status=status)
            console.print(f"[green]Published! URL: {result_pub.get('blog_url')}[/green]")

    asyncio.run(_run())


# ─── Database ─────────────────────────────────────────────────────────────────

@db_app.command("migrate")
def db_migrate():
    """Run database migrations."""
    config, _ = _init()
    from pipeline.database.migrations import run_migrations

    async def _run():
        await run_migrations(config.pipeline_db_url)
        console.print("[green]Migrations complete.[/green]")

    asyncio.run(_run())


@db_app.command("stats")
def db_stats():
    """Show database record counts."""
    config, db_repo = _init()

    async def _run():
        stats = await db_repo.get_db_stats()
        table = Table(title="Database Stats")
        table.add_column("Table")
        table.add_column("Records", justify="right", style="cyan")
        for name, count in stats.items():
            table.add_row(name, str(count))
        console.print(table)

    asyncio.run(_run())


# ─── Failures ────────────────────────────────────────────────────────────────

@failures_app.command("list")
def failures_list(
    stage: Optional[str] = typer.Option(None, "--stage"),
    limit: int = typer.Option(50, "--limit"),
):
    """List pipeline failures."""
    config, db_repo = _init()

    async def _run():
        failures = await db_repo.get_failures(stage=stage, limit=limit)
        table = Table(title="Failures")
        table.add_column("ID", width=6)
        table.add_column("Stage", width=10)
        table.add_column("Error Type")
        table.add_column("Message")
        table.add_column("Time")
        for f in failures:
            table.add_row(
                str(f.id), f.stage or "", f.error_type or "",
                (f.message or "")[:80], str(f.failed_at)[:19],
            )
        console.print(table)

    asyncio.run(_run())


@failures_app.command("retry")
def failures_retry(stage: str = typer.Option(..., "--stage")):
    """Retry failed URLs/articles for a given stage."""
    console.print(f"[yellow]Retry for stage '{stage}' — reset statuses in DB to re-queue.[/yellow]")
    console.print("Run `python -m pipeline.main pipeline run` after resetting.")


# ─── Cache ───────────────────────────────────────────────────────────────────

@cache_app.command("clean")
def cache_clean(older_than_days: int = typer.Option(30, "--older-than-days")):
    """Clean old media cache files."""
    import os
    import time
    media_dir = "pipeline/media_cache"
    if not os.path.exists(media_dir):
        console.print("[yellow]No media cache found.[/yellow]")
        return
    cutoff = time.time() - (older_than_days * 86400)
    removed = 0
    for root, _, files in os.walk(media_dir):
        for fname in files:
            fpath = os.path.join(root, fname)
            if os.path.getmtime(fpath) < cutoff:
                os.remove(fpath)
                removed += 1
    console.print(f"[green]Removed {removed} files older than {older_than_days} days.[/green]")


if __name__ == "__main__":
    app()
