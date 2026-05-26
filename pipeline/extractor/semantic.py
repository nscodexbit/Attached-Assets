from bs4 import BeautifulSoup
from ..utils.logger import get_logger

logger = get_logger(__name__)

CONTENT_TAGS = ["article", "main", "section", "[role='main']", "[role='article']"]
NOISE_TAGS = ["nav", "header", "footer", "aside", "script", "style", "noscript",
              "form", "button", "iframe", "advertisement", ".ad", ".ads", ".sidebar",
              ".navigation", ".menu", ".cookie", ".popup", ".modal"]


def extract_semantic(html: str) -> dict | None:
    soup = BeautifulSoup(html, "lxml")

    for tag in soup(["script", "style", "noscript", "iframe"]):
        tag.decompose()

    content_node = None
    for selector in CONTENT_TAGS:
        node = soup.select_one(selector)
        if node and len(node.get_text(strip=True)) > 300:
            content_node = node
            break

    if not content_node:
        content_node = soup.find("body")

    if not content_node:
        return None

    title = _extract_title(soup)
    author = _extract_author(soup)
    date = _extract_date(soup)
    body_html = _clean_content(content_node)
    body_text = BeautifulSoup(body_html, "lxml").get_text(separator=" ", strip=True)
    images = _extract_images(content_node)
    headings = _extract_headings(content_node)

    if len(body_text.split()) < 100:
        return None

    return {
        "title": title,
        "author": author,
        "date": date,
        "body_html": body_html,
        "body_text": body_text,
        "images": images,
        "headings": headings,
        "word_count": len(body_text.split()),
    }


def _extract_title(soup: BeautifulSoup) -> str:
    for selector in ["h1", "meta[property='og:title']", "title"]:
        el = soup.select_one(selector)
        if el:
            return (el.get("content") or el.get_text()).strip()
    return ""


def _extract_author(soup: BeautifulSoup) -> str | None:
    for selector in [
        "[rel='author']", ".author", ".byline", "[itemprop='author']",
        "meta[name='author']", "meta[property='article:author']",
    ]:
        el = soup.select_one(selector)
        if el:
            return (el.get("content") or el.get_text()).strip()
    return None


def _extract_date(soup: BeautifulSoup) -> str | None:
    for selector in [
        "time[datetime]", "meta[property='article:published_time']",
        "meta[name='publishdate']", "[itemprop='datePublished']",
    ]:
        el = soup.select_one(selector)
        if el:
            return (el.get("datetime") or el.get("content") or el.get_text()).strip()
    return None


def _clean_content(node) -> str:
    import copy
    node = copy.copy(node)
    for tag in node.find_all(["script", "style", "nav", "footer", "header",
                               "aside", "form", "button", "iframe", "ins"]):
        tag.decompose()
    for tag in node.find_all(class_=["ad", "ads", "sidebar", "nav", "footer",
                                      "header", "menu", "popup", "cookie", "share",
                                      "social", "related", "recommended"]):
        tag.decompose()
    return str(node)


def _extract_images(node) -> list[dict]:
    images = []
    for img in node.find_all("img"):
        src = img.get("src") or img.get("data-src") or img.get("data-lazy-src")
        if src and src.startswith("http"):
            images.append({
                "url": src,
                "alt": img.get("alt", ""),
                "srcset": img.get("srcset", ""),
            })
    return images


def _extract_headings(node) -> list[str]:
    headings = []
    for tag in node.find_all(["h1", "h2", "h3", "h4"]):
        text = tag.get_text(strip=True)
        if text:
            headings.append(text)
    return headings
