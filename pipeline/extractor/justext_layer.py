import justext
from bs4 import BeautifulSoup
from ..utils.logger import get_logger

logger = get_logger(__name__)


def extract_justext(html: str) -> dict | None:
    try:
        paragraphs = justext.justext(html, justext.get_stoplist("English"))
        good_paragraphs = [p for p in paragraphs if not p.is_boilerplate]

        if not good_paragraphs:
            return None

        body_text = "\n\n".join(p.text for p in good_paragraphs)
        body_html = "".join(f"<p>{p.text}</p>" for p in good_paragraphs)

        if len(body_text.split()) < 100:
            return None

        soup = BeautifulSoup(html, "lxml")
        title = ""
        title_el = soup.find("title")
        if title_el:
            title = title_el.get_text(strip=True)
        h1 = soup.find("h1")
        if h1:
            title = h1.get_text(strip=True)

        headings = [h.get_text(strip=True) for h in soup.find_all(["h1", "h2", "h3"])]

        return {
            "title": title,
            "author": None,
            "date": None,
            "body_html": body_html,
            "body_text": body_text,
            "images": [],
            "headings": headings,
            "word_count": len(body_text.split()),
        }
    except Exception as e:
        logger.warning("JusText extraction failed", error=str(e))
        return None
