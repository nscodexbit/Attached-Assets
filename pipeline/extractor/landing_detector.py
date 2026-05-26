from bs4 import BeautifulSoup
from ..utils.logger import get_logger

logger = get_logger(__name__)

MIN_WORD_COUNT = 300
MAX_CTA_BUTTONS = 5
MIN_TEXT_TO_LINK_RATIO = 0.3
MIN_PARAGRAPHS = 3

CTA_PATTERNS = [
    "buy now", "sign up", "get started", "free trial", "subscribe",
    "download now", "add to cart", "order now", "claim now", "limited time",
    "click here", "learn more", "shop now", "get it now", "try free",
]


def is_landing_page(extracted: dict) -> bool:
    word_count = extracted.get("word_count", 0)
    if word_count < MIN_WORD_COUNT:
        logger.debug("Rejected: low word count", word_count=word_count)
        return True

    body_html = extracted.get("body_html", "")
    soup = BeautifulSoup(body_html, "lxml")

    cta_count = 0
    full_text = soup.get_text(" ", strip=True).lower()
    for pattern in CTA_PATTERNS:
        cta_count += full_text.count(pattern)
    if cta_count > MAX_CTA_BUTTONS:
        logger.debug("Rejected: too many CTA signals", cta_count=cta_count)
        return True

    all_text = soup.get_text(" ", strip=True)
    all_links = soup.find_all("a")
    link_text = " ".join(a.get_text(" ", strip=True) for a in all_links)
    if len(all_text) > 0:
        ratio = 1 - (len(link_text) / max(len(all_text), 1))
        if ratio < MIN_TEXT_TO_LINK_RATIO:
            logger.debug("Rejected: low text-to-link ratio", ratio=ratio)
            return True

    h1_count = len(soup.find_all("h1"))
    if h1_count == 0:
        logger.debug("Rejected: no H1 tag")
        return True

    paragraphs = [p.get_text(strip=True) for p in soup.find_all("p") if len(p.get_text(strip=True)) > 20]
    if len(paragraphs) < MIN_PARAGRAPHS:
        logger.debug("Rejected: too few paragraphs", paragraphs=len(paragraphs))
        return True

    return False
