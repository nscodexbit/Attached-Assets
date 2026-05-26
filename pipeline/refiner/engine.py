import re
import json
import spacy
from bs4 import BeautifulSoup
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
            logger.warning("spaCy model not found; using blank model for refiner")
            _nlp = spacy.blank("en")
    return _nlp


def refine_article(article: dict, seo_data: dict, existing_slugs: set[str] | None = None) -> dict:
    title = article.get("title", "").strip()
    body_html = article.get("body_html", "")
    body_text = article.get("body_text", "")
    images = article.get("images", [])

    refined_html = _fix_html_structure(body_html)
    refined_html = _normalize_headings(refined_html)
    refined_html = _wrap_orphaned_text(refined_html)
    refined_html = _wrap_code_blocks(refined_html)
    refined_html = _remove_duplicate_paragraphs(refined_html)

    meta_description = _generate_meta_description(body_text)
    slug = seo_data.get("suggested_slug") or slugify(title)
    if existing_slugs:
        from ..utils.slug import make_unique_slug
        slug = make_unique_slug(slug, existing_slugs)

    labels = _extract_labels(body_text)

    logger.info(
        "Article refined",
        title=title[:60],
        slug=slug,
        labels=labels,
        meta_len=len(meta_description),
    )

    return {
        "title": title,
        "body_html": refined_html,
        "meta_description": meta_description,
        "slug": slug,
        "labels": json.dumps(labels),
    }


def _fix_html_structure(html: str) -> str:
    soup = BeautifulSoup(html, "lxml")
    for tag in soup.find_all(["script", "style", "nav", "footer", "header", "iframe", "ins"]):
        tag.decompose()
    return str(soup.body or soup) if soup.body else html


def _normalize_headings(html: str) -> str:
    soup = BeautifulSoup(html, "lxml")
    h1_tags = soup.find_all("h1")
    if len(h1_tags) > 1:
        for h1 in h1_tags[1:]:
            h1.name = "h2"
    return str(soup)


def _wrap_orphaned_text(html: str) -> str:
    soup = BeautifulSoup(html, "lxml")
    body = soup.find("body") or soup

    for child in list(body.children):
        if hasattr(child, "name") and child.name is None:
            text = str(child).strip()
            if text and len(text) > 20:
                new_p = soup.new_tag("p")
                new_p.string = text
                child.replace_with(new_p)

    return str(soup)


def _wrap_code_blocks(html: str) -> str:
    pattern = re.compile(r"```([a-z]*)\n(.*?)```", re.DOTALL)

    def replacer(m):
        lang = m.group(1)
        code = m.group(2).strip()
        lang_attr = f' class="language-{lang}"' if lang else ""
        return f"<pre><code{lang_attr}>{code}</code></pre>"

    return pattern.sub(replacer, html)


def _remove_duplicate_paragraphs(html: str) -> str:
    import hashlib
    soup = BeautifulSoup(html, "lxml")
    seen_hashes = set()

    for p in soup.find_all("p"):
        text = p.get_text(strip=True)
        if not text:
            continue
        h = hashlib.md5(text.lower().encode()).hexdigest()
        if h in seen_hashes:
            p.decompose()
        else:
            seen_hashes.add(h)

    return str(soup)


def _generate_meta_description(body_text: str) -> str:
    if not body_text:
        return ""

    nlp = _get_nlp()
    try:
        doc = nlp(body_text[:2000])
        sentences = list(doc.sents)
        if not sentences:
            return body_text[:160].strip()

        desc = ""
        for sent in sentences[:3]:
            text = sent.text.strip()
            if not text:
                continue
            if len(desc) + len(text) + 1 <= 160:
                desc = (desc + " " + text).strip()
            else:
                break

        if len(desc) > 160:
            desc = desc[:157].rstrip() + "..."

        return desc
    except Exception:
        return body_text[:160].strip()


def _extract_labels(body_text: str, max_labels: int = 5) -> list[str]:
    try:
        nlp = spacy.load("en_core_web_sm")
        doc = nlp(body_text[:5000])
        entities: dict[str, int] = {}
        for ent in doc.ents:
            if ent.label_ in ("GPE", "ORG", "PRODUCT", "EVENT", "NORP"):
                name = ent.text.strip()
                if 3 <= len(name) <= 30:
                    entities[name] = entities.get(name, 0) + 1

        sorted_ents = sorted(entities.items(), key=lambda x: x[1], reverse=True)
        labels = [e[0] for e in sorted_ents[:max_labels]]
        return labels
    except Exception:
        from ..utils.text import extract_keywords
        return extract_keywords(body_text, top_n=max_labels)
