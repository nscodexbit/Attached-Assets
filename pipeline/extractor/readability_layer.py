from readability import Document
from bs4 import BeautifulSoup
from ..utils.logger import get_logger

logger = get_logger(__name__)


def extract_readability(html: str) -> dict | None:
    try:
        doc = Document(html)
        title = doc.title().strip()
        summary_html = doc.summary(html_partial=True)

        soup = BeautifulSoup(summary_html, "lxml")
        body_text = soup.get_text(separator=" ", strip=True)

        if len(body_text.split()) < 100:
            return None

        images = []
        for img in soup.find_all("img"):
            src = img.get("src") or img.get("data-src")
            if src and src.startswith("http"):
                images.append({"url": src, "alt": img.get("alt", ""), "srcset": img.get("srcset", "")})

        headings = [h.get_text(strip=True) for h in soup.find_all(["h1", "h2", "h3", "h4"])]

        return {
            "title": title,
            "author": None,
            "date": None,
            "body_html": summary_html,
            "body_text": body_text,
            "images": images,
            "headings": headings,
            "word_count": len(body_text.split()),
        }
    except Exception as e:
        logger.warning("Readability extraction failed", error=str(e))
        return None
