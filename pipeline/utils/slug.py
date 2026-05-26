import re
import unicodedata
from .text import STOPWORDS


def slugify(text: str, max_length: int = 70) -> str:
    text = unicodedata.normalize("NFKD", text)
    text = text.encode("ascii", "ignore").decode("ascii")
    text = text.lower()
    text = re.sub(r"[^\w\s-]", "", text)
    tokens = text.split()
    tokens = [t for t in tokens if t not in STOPWORDS and len(t) > 1]
    slug = "-".join(tokens)
    slug = re.sub(r"-+", "-", slug).strip("-")
    return slug[:max_length]


def is_unique_slug(slug: str, existing: set[str]) -> bool:
    return slug not in existing


def make_unique_slug(slug: str, existing: set[str]) -> str:
    if slug not in existing:
        return slug
    counter = 1
    while f"{slug}-{counter}" in existing:
        counter += 1
    return f"{slug}-{counter}"
