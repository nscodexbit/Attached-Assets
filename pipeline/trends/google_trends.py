import asyncio
from typing import Optional
from pytrends.request import TrendReq
from ..utils.logger import get_logger

logger = get_logger(__name__)


async def fetch_google_trends(geo: str = "US", limit: int = 20) -> list[dict]:
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, _fetch_sync, geo, limit)


def _fetch_sync(geo: str, limit: int) -> list[dict]:
    try:
        pytrends = TrendReq(hl="en-US", tz=360, timeout=(10, 25))
        trending = pytrends.trending_searches(pn=_geo_to_country(geo))
        topics = []
        seen = set()
        for item in trending.values.tolist():
            topic = str(item[0]).strip()
            if topic and topic.lower() not in seen and len(topic) > 3:
                seen.add(topic.lower())
                topics.append({"topic": topic, "score": 0.9, "source": "google"})
                if len(topics) >= limit:
                    break

        # Also try daily trends for more variety
        try:
            daily = pytrends.today_searches(pn=geo)
            for topic in daily.tolist():
                topic = str(topic).strip()
                if topic and topic.lower() not in seen and len(topic) > 3:
                    seen.add(topic.lower())
                    topics.append({"topic": topic, "score": 0.8, "source": "google"})
        except Exception:
            pass

        logger.info("Google Trends fetched", count=len(topics))
        return topics[:limit]
    except Exception as e:
        logger.warning("Google Trends fetch failed", error=str(e))
        return []


def _geo_to_country(geo: str) -> str:
    mapping = {
        "US": "united_states",
        "GB": "united_kingdom",
        "CA": "canada",
        "AU": "australia",
        "IN": "india",
    }
    return mapping.get(geo.upper(), "united_states")
