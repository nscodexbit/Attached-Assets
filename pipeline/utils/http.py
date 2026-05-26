import asyncio
import aiohttp
from typing import Optional, Any
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from .logger import get_logger

logger = get_logger(__name__)

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

_session: Optional[aiohttp.ClientSession] = None


async def get_session(proxy: Optional[str] = None) -> aiohttp.ClientSession:
    global _session
    if _session is None or _session.closed:
        connector = aiohttp.TCPConnector(limit=20, ssl=False)
        timeout = aiohttp.ClientTimeout(total=30, connect=10)
        _session = aiohttp.ClientSession(
            headers=DEFAULT_HEADERS,
            connector=connector,
            timeout=timeout,
        )
    return _session


async def close_session() -> None:
    global _session
    if _session and not _session.closed:
        await _session.close()
        await asyncio.sleep(0.25)
        _session = None


def close_session_sync() -> None:
    """Call from atexit or CLI teardown to suppress 'Unclosed client session' warnings."""
    global _session
    import asyncio as _asyncio
    if _session and not _session.closed:
        try:
            loop = _asyncio.get_event_loop()
            if loop.is_running():
                loop.create_task(_session.close())
            else:
                loop.run_until_complete(_session.close())
        except Exception:
            pass
        _session = None


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=2, min=2, max=16),
    retry=retry_if_exception_type((aiohttp.ClientError, asyncio.TimeoutError)),
    reraise=True,
)
async def fetch_text(
    url: str,
    proxy: Optional[str] = None,
    headers: Optional[dict] = None,
    timeout: int = 30,
) -> str:
    session = await get_session()
    req_headers = {**DEFAULT_HEADERS, **(headers or {})}
    async with session.get(
        url,
        headers=req_headers,
        proxy=proxy,
        timeout=aiohttp.ClientTimeout(total=timeout),
        allow_redirects=True,
    ) as resp:
        resp.raise_for_status()
        return await resp.text(errors="replace")


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=2, min=2, max=16),
    retry=retry_if_exception_type((aiohttp.ClientError, asyncio.TimeoutError)),
    reraise=True,
)
async def fetch_bytes(
    url: str,
    proxy: Optional[str] = None,
    timeout: int = 30,
) -> bytes:
    session = await get_session()
    async with session.get(
        url,
        proxy=proxy,
        timeout=aiohttp.ClientTimeout(total=timeout),
        allow_redirects=True,
    ) as resp:
        resp.raise_for_status()
        return await resp.read()


async def check_robots_txt(url: str) -> bool:
    """
    Quick robots.txt check — 5 s timeout, no retries.
    Returns True (allowed) on any network error so the pipeline keeps moving.
    """
    from urllib.parse import urlparse, urljoin
    from urllib.robotparser import RobotFileParser
    try:
        parsed = urlparse(url)
        robots_url = urljoin(f"{parsed.scheme}://{parsed.netloc}", "/robots.txt")
        session = await get_session()
        async with session.get(
            robots_url,
            timeout=aiohttp.ClientTimeout(total=5),
            allow_redirects=True,
        ) as resp:
            if resp.status >= 400:
                return True
            text = await resp.text(errors="replace")
        rp = RobotFileParser()
        rp.parse(text.splitlines())
        return rp.can_fetch("*", url)
    except Exception:
        return True
