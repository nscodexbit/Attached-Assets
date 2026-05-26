import asyncio
from typing import Optional
import praw
from ..utils.logger import get_logger

logger = get_logger(__name__)

SUBREDDITS = ["news", "technology", "worldnews", "science", "business", "todayilearned"]


async def fetch_reddit_trends(
    client_id: str,
    client_secret: str,
    user_agent: str = "pipeline/1.0",
    limit: int = 20,
) -> list[dict]:
    if not client_id or not client_secret:
        logger.info("Reddit credentials not set, skipping Reddit trends")
        return []
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, _fetch_sync, client_id, client_secret, user_agent, limit)


def _fetch_sync(client_id: str, client_secret: str, user_agent: str, limit: int) -> list[dict]:
    try:
        reddit = praw.Reddit(
            client_id=client_id,
            client_secret=client_secret,
            user_agent=user_agent,
            check_for_async=False,
        )
        topics = []
        seen = set()
        per_sub = max(3, limit // len(SUBREDDITS))

        for sub_name in SUBREDDITS:
            try:
                subreddit = reddit.subreddit(sub_name)
                for post in subreddit.hot(limit=per_sub):
                    title = post.title.strip()
                    if title and title.lower() not in seen and len(title) > 10:
                        seen.add(title.lower())
                        score = min(0.95, post.score / 10000)
                        topics.append({
                            "topic": title,
                            "score": max(0.5, score),
                            "source": "reddit",
                        })
            except Exception as e:
                logger.warning("Reddit subreddit error", subreddit=sub_name, error=str(e))
                continue

        topics.sort(key=lambda x: x["score"], reverse=True)
        logger.info("Reddit trends fetched", count=len(topics))
        return topics[:limit]
    except Exception as e:
        logger.warning("Reddit fetch failed", error=str(e))
        return []
