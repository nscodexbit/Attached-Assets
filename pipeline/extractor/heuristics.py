import re
from bs4 import BeautifulSoup
from ..utils.logger import get_logger

logger = get_logger(__name__)

MIN_PARAGRAPH_WORDS = 30
MIN_PARAGRAPHS = 3


def extract_heuristics(html: str) -> dict | None:
    try:
        soup = BeautifulSoup(html, "lxml")

        for tag in soup(["script", "style", "noscript", "iframe", "nav", "footer",
                          "header", "aside", "form", "ins", "button"]):
            tag.decompose()

        paragraphs = []
        for p in soup.find_all("p"):
            text = p.get_text(strip=True)
            words = len(text.split())
            if words >= MIN_PARAGRAPH_WORDS:
                paragraphs.append(text)

        if len(paragraphs) < MIN_PARAGRAPHS:
            divs = soup.find_all("div")
            for div in divs:
                children = [c for c in div.children if hasattr(c, "get_text")]
                if len(children) >= 3:
                    text = div.get_text(separator=" ", strip=True)
                    if len(text.split()) >= 200:
                        paragraphs.append(text)

        if not paragraphs:
            return None

        body_text = "\n\n".join(paragraphs)
        body_html = "".join(f"<p>{p}</p>" for p in paragraphs)

        if len(body_text.split()) < 100:
            return None

        title = ""
        h1 = soup.find("h1")
        if h1:
            title = h1.get_text(strip=True)
        if not title:
            title_tag = soup.find("title")
            if title_tag:
                title = title_tag.get_text(strip=True)

        headings = [h.get_text(strip=True) for h in soup.find_all(["h2", "h3", "h4"])]

        images = []
        for img in soup.find_all("img"):
            src = img.get("src") or img.get("data-src")
            if src and src.startswith("http"):
                images.append({"url": src, "alt": img.get("alt", ""), "srcset": ""})

        return {
            "title": title,
            "author": None,
            "date": None,
            "body_html": body_html,
            "body_text": body_text,
            "images": images,
            "headings": headings,
            "word_count": len(body_text.split()),
        }
    except Exception as e:
        logger.warning("Heuristic extraction failed", error=str(e))
        return None
