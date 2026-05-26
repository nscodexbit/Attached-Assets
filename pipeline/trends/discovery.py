from ..config import get_config
from .google_trends import fetch_google_trends
from .reddit_trends import fetch_reddit_trends
from .rss_trends import fetch_rss_trends
from .normalizer import cluster_and_deduplicate, rank_topics
from ..utils.logger import get_logger

logger = get_logger(__name__)


async def discover_trends() -> list[dict]:
    config = get_config()

    logger.info("Starting trend discovery")

    google_topics, reddit_topics, rss_topics = await _gather_all(config)

    all_topics = google_topics + reddit_topics + rss_topics
    logger.info("Raw topics gathered", count=len(all_topics))

    deduplicated = cluster_and_deduplicate(all_topics)
    ranked = rank_topics(deduplicated, top_n=config.max_trends_per_run)

    logger.info("Trend discovery complete", final_count=len(ranked))
    return ranked


async def _gather_all(config) -> tuple[list, list, list]:
    import asyncio

    tasks = [
        fetch_google_trends(geo=config.geo_target, limit=25),
        fetch_reddit_trends(
            client_id=config.reddit_client_id,
            client_secret=config.reddit_client_secret,
            user_agent=config.reddit_user_agent,
            limit=25,
        ),
        fetch_rss_trends(limit=25),
    ]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    google = results[0] if not isinstance(results[0], Exception) else []
    reddit = results[1] if not isinstance(results[1], Exception) else []
    rss = results[2] if not isinstance(results[2], Exception) else []
    return google, reddit, rss
