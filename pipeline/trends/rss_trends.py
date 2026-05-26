import asyncio
import feedparser
from ..utils.logger import get_logger

logger = get_logger(__name__)

RSS_FEEDS = [
    ("BBC News", "http://feeds.bbci.co.uk/news/rss.xml"),
    ("Reuters", "https://feeds.reuters.com/reuters/topNews"),
    ("TechCrunch", "https://techcrunch.com/feed/"),
    ("Hacker News", "https://hnrss.org/frontpage"),
    ("NPR News", "https://feeds.npr.org/1001/rss.xml"),
    ("The Verge", "https://www.theverge.com/rss/index.xml"),
    ("Ars Technica", "http://feeds.arstechnica.com/arstechnica/index"),
    ("Wired", "https://www.wired.com/feed/rss"),
]


async def fetch_rss_trends(limit: int = 20) -> list[dict]:
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, _fetch_sync, limit)


def _fetch_sync(limit: int) -> list[dict]:
    topics = []
    seen = set()

    for feed_name, feed_url in RSS_FEEDS:
        try:
            feed = feedparser.parse(feed_url)
            for entry in feed.entries[:5]:
                title = getattr(entry, "title", "").strip()
                if title and title.lower() not in seen and len(title) > 10:
                    seen.add(title.lower())
                    topics.append({
                        "topic": title,
                        "score": 0.75,
                        "source": "rss",
                        "url": getattr(entry, "link", ""),
                    })
        except Exception as e:
            logger.warning("RSS feed error", feed=feed_name, error=str(e))
            continue

    logger.info("RSS trends fetched", count=len(topics))
    return topics[:limit]
