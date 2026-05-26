import re
import textstat
from ..utils.text import extract_keywords
from ..utils.slug import slugify
from ..utils.logger import get_logger

logger = get_logger(__name__)


def analyze_seo(article: dict) -> dict:
    title = article.get("title", "")
    body_text = article.get("body_text", "")
    body_html = article.get("body_html", "")
    headings = article.get("headings", [])
    images = article.get("images", [])

    keywords = extract_keywords(body_text, top_n=5)
    primary_kw = keywords[0] if keywords else ""

    title_score = _score_title(title, primary_kw)
    keyword_density = _score_keyword_density(body_text, primary_kw)
    heading_score = _score_headings(headings)
    readability = _score_readability(body_text)
    paragraph_score = _score_paragraphs(body_text)
    image_alt_score = _score_image_alts(images)
    slug = slugify(title)
    slug_score = _score_slug(slug, primary_kw)

    global_score = (
        title_score * 0.20
        + keyword_density * 0.15
        + heading_score * 0.15
        + readability * 0.10
        + paragraph_score * 0.10
        + image_alt_score * 0.10
        + slug_score * 0.05
        + min(100.0, keyword_density) * 0.15
    )

    passed = global_score >= 70

    logger.info(
        "SEO analyzed",
        global_score=round(global_score, 2),
        passed=passed,
        title=title[:60],
        primary_keyword=primary_kw,
    )

    return {
        "global_score": round(global_score, 2),
        "title_score": round(title_score, 2),
        "keyword_density": round(keyword_density, 2),
        "heading_score": round(heading_score, 2),
        "readability": round(readability, 2),
        "slug_score": round(slug_score, 2),
        "passed": passed,
        "primary_keyword": primary_kw,
        "suggested_slug": slug,
    }


def _score_title(title: str, keyword: str) -> float:
    if not title:
        return 0.0
    score = 0.0
    length = len(title)
    if 50 <= length <= 65:
        score += 60.0
    elif 40 <= length < 50 or 65 < length <= 75:
        score += 35.0
    elif length > 0:
        score += 10.0
    if keyword and keyword.lower() in title.lower():
        score += 40.0
    return min(100.0, score)


def _score_keyword_density(text: str, keyword: str) -> float:
    if not text or not keyword:
        return 50.0
    words = text.lower().split()
    if not words:
        return 0.0
    kw_count = sum(1 for w in words if keyword in w)
    density_pct = (kw_count / len(words)) * 100
    if 0.5 <= density_pct <= 2.5:
        return 100.0
    elif 0.3 <= density_pct < 0.5 or 2.5 < density_pct <= 4.0:
        return 60.0
    elif density_pct > 4.0:
        return 20.0
    return 30.0


def _score_headings(headings: list[str]) -> float:
    if not headings:
        return 0.0
    score = 0.0
    if len(headings) >= 1:
        score += 40.0
    if len(headings) >= 3:
        score += 30.0
    if len(headings) >= 5:
        score += 30.0
    return min(100.0, score)


def _score_readability(text: str) -> float:
    if not text:
        return 0.0
    try:
        score = textstat.flesch_reading_ease(text)
        if score > 50:
            return min(100.0, score)
        return max(0.0, score)
    except Exception:
        return 50.0


def _score_paragraphs(text: str) -> float:
    if not text:
        return 0.0
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    if not paragraphs:
        return 0.0
    sentence_counts = []
    for p in paragraphs:
        sents = re.split(r"[.!?]+", p)
        sents = [s for s in sents if s.strip()]
        sentence_counts.append(len(sents))

    avg = sum(sentence_counts) / len(sentence_counts) if sentence_counts else 0
    if 3 <= avg <= 5:
        return 100.0
    elif 2 <= avg < 3 or 5 < avg <= 7:
        return 60.0
    return 30.0


def _score_image_alts(images: list[dict]) -> float:
    if not images:
        return 80.0
    images_with_alt = sum(1 for img in images if img.get("alt", "").strip())
    return (images_with_alt / len(images)) * 100


def _score_slug(slug: str, keyword: str) -> float:
    if not slug:
        return 0.0
    score = 0.0
    if len(slug) <= 70:
        score += 50.0
    if keyword and keyword.replace(" ", "-").lower() in slug:
        score += 50.0
    elif keyword and any(kw_part in slug for kw_part in keyword.lower().split()):
        score += 25.0
    return min(100.0, score)
