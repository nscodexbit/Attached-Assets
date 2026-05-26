import re
import spacy
from ..utils.slug import slugify
from ..utils.logger import get_logger

logger = get_logger(__name__)

_nlp = None


def _get_nlp():
    global _nlp
    if _nlp is None:
        try:
            _nlp = spacy.load("en_core_web_sm")
        except OSError:
            _nlp = spacy.blank("en")
    return _nlp


def generate_seo_filename(slug: str, index: int) -> str:
    clean_slug = slug[:50].strip("-")
    return f"{clean_slug}-{index + 1}.webp"


def generate_alt_text(title: str, context_text: str = "", image_index: int = 0) -> str:
    if not title:
        return f"Image {image_index + 1}"

    nlp = _get_nlp()
    alt = title.strip()

    if context_text:
        try:
            doc = nlp(context_text[:1000])
            noun_phrases = [chunk.text for chunk in doc.noun_chunks if len(chunk.text) > 4]
            if noun_phrases:
                first_np = noun_phrases[0][:40]
                alt = f"{alt} - {first_np}"
        except Exception:
            pass

    return alt[:125]
