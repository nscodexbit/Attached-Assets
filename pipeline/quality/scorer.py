import re
import spacy
import textstat
from ..utils.logger import get_logger

logger = get_logger(__name__)

_nlp = None

SPAM_PATTERNS = re.compile(
    r"\b(buy now|click here|limited time|free offer|act now|order now|"
    r"special discount|100% free|money back|risk free|guaranteed|"
    r"no credit card|winner|congratulations|you've been selected|"
    r"earn money|work from home|make money fast)\b",
    re.IGNORECASE,
)


def _get_nlp():
    global _nlp
    if _nlp is None:
        try:
            _nlp = spacy.load("en_core_web_sm", disable=["parser", "ner"])
            _nlp.enable_pipe("senter")
        except OSError:
            logger.warning("spaCy model not found; using blank model")
            _nlp = spacy.blank("en")
    return _nlp


def score_quality(article: dict) -> dict:
    body_text = article.get("body_text", "")
    word_count = article.get("word_count", 0)

    readability_score = _score_readability(body_text)
    sentence_diversity = _score_sentence_diversity(body_text)
    semantic_richness = _score_semantic_richness(body_text)
    structure_score = _score_structure(article)
    factual_density = _score_factual_density(body_text)
    keyword_stuffing = _score_keyword_stuffing(body_text)
    spam_score = _score_spam(body_text)
    word_count_ok = word_count >= 400

    global_score = (
        readability_score * 0.20
        + sentence_diversity * 0.15
        + semantic_richness * 0.15
        + structure_score * 0.15
        + factual_density * 0.15
        + keyword_stuffing * 0.10
        + (100 - spam_score) * 0.10
        + (100 if word_count_ok else 30) * 0.05
    )

    passed = global_score >= 70
    review = 60 <= global_score < 70

    logger.info(
        "Quality scored",
        global_score=round(global_score, 2),
        passed=passed,
        word_count=word_count,
    )

    return {
        "global_score": round(global_score, 2),
        "readability": round(readability_score, 2),
        "structure": round(structure_score, 2),
        "semantic_rich": round(semantic_richness, 2),
        "spam_score": round(spam_score, 2),
        "word_count_ok": word_count_ok,
        "passed": passed,
        "review_queue": review,
    }


def _score_readability(text: str) -> float:
    if not text:
        return 0.0
    try:
        score = textstat.flesch_reading_ease(text)
        return max(0.0, min(100.0, score))
    except Exception:
        return 50.0


def _score_sentence_diversity(text: str) -> float:
    if not text:
        return 0.0
    try:
        nlp = _get_nlp()
        doc = nlp(text[:50000])
        sentences = list(doc.sents)
        if len(sentences) < 3:
            return 30.0
        lengths = [len(s) for s in sentences]
        mean_len = sum(lengths) / len(lengths)
        if mean_len == 0:
            return 30.0
        variance = sum((l - mean_len) ** 2 for l in lengths) / len(lengths)
        std = variance ** 0.5
        cv = std / mean_len
        return min(100.0, cv * 200)
    except Exception:
        return 50.0


def _score_semantic_richness(text: str) -> float:
    if not text:
        return 0.0
    try:
        nlp = _get_nlp()
        doc = nlp(text[:50000])
        lemmas = [t.lemma_.lower() for t in doc if not t.is_stop and not t.is_punct and t.is_alpha]
        if not lemmas:
            return 0.0
        unique_ratio = len(set(lemmas)) / len(lemmas)
        return min(100.0, unique_ratio * 150)
    except Exception:
        return 50.0


def _score_structure(article: dict) -> float:
    score = 0.0
    headings = article.get("headings", [])
    body_text = article.get("body_text", "")

    if headings:
        h2_count = sum(1 for h in headings if h)
        score += min(40.0, h2_count * 8)

    if body_text:
        paragraphs = [p.strip() for p in body_text.split("\n\n") if p.strip()]
        if paragraphs:
            avg_words = sum(len(p.split()) for p in paragraphs) / len(paragraphs)
            if 40 <= avg_words <= 120:
                score += 40.0
            elif 20 <= avg_words < 40 or 120 < avg_words <= 200:
                score += 20.0
            score += min(20.0, len(paragraphs) * 2)

    return min(100.0, score)


def _score_factual_density(text: str) -> float:
    if not text:
        return 0.0
    try:
        nlp = _get_nlp()
        try:
            ner_nlp = spacy.load("en_core_web_sm")
        except Exception:
            return 50.0

        doc = ner_nlp(text[:50000])
        entity_count = len(doc.ents)
        word_count = len(text.split())
        if word_count == 0:
            return 0.0

        density = (entity_count / word_count) * 100
        return min(100.0, density * 10)
    except Exception:
        return 50.0


def _score_keyword_stuffing(text: str) -> float:
    if not text:
        return 100.0
    words = re.findall(r"\b[a-z]{3,}\b", text.lower())
    if not words:
        return 100.0

    freq: dict[str, int] = {}
    for w in words:
        freq[w] = freq.get(w, 0) + 1

    top5 = sorted(freq.values(), reverse=True)[:5]
    if len(top5) < 2:
        return 100.0

    mean = sum(top5) / len(top5)
    variance = sum((v - mean) ** 2 for v in top5) / len(top5)
    std = variance ** 0.5
    cv = std / mean if mean > 0 else 0

    return min(100.0, cv * 100)


def _score_spam(text: str) -> float:
    if not text:
        return 0.0
    matches = len(SPAM_PATTERNS.findall(text))
    word_count = max(1, len(text.split()))
    spam_rate = (matches / word_count) * 1000
    return min(100.0, spam_rate * 10)
