from ..utils.text import sha256_hash
from ..utils.logger import get_logger
from .semantic import extract_semantic
from .readability_layer import extract_readability
from .justext_layer import extract_justext
from .heuristics import extract_heuristics
from .landing_detector import is_landing_page

logger = get_logger(__name__)


def extract_article(html: str) -> dict | None:
    if not html or len(html) < 500:
        logger.warning("HTML too short to extract")
        return None

    result = None

    for layer_name, extractor in [
        ("semantic", extract_semantic),
        ("readability", extract_readability),
        ("justext", extract_justext),
        ("heuristics", extract_heuristics),
    ]:
        try:
            candidate = extractor(html)
            if candidate and candidate.get("word_count", 0) >= 300:
                if result is None or candidate["word_count"] > result["word_count"]:
                    result = candidate
                    result["_layer"] = layer_name
                    logger.debug("Better extraction found", layer=layer_name, words=candidate["word_count"])
        except Exception as e:
            logger.warning("Extractor layer error", layer=layer_name, error=str(e))

    if not result:
        logger.warning("All extraction layers failed")
        return None

    body_text = result.get("body_text", "")
    content_hash = sha256_hash(body_text[:2000])
    result["content_hash"] = content_hash

    landing = is_landing_page(result)
    result["is_landing_page"] = landing

    if landing:
        logger.info("Article rejected as landing page")
        return None

    logger.info(
        "Article extracted",
        layer=result.get("_layer"),
        word_count=result["word_count"],
        title=result.get("title", "")[:60],
    )
    return result
