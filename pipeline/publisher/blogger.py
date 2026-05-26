import asyncio
import json
import time
from datetime import datetime
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from tenacity import retry, stop_after_attempt, wait_fixed, retry_if_exception_type
from ..utils.text import sha256_hash
from ..utils.logger import get_logger

logger = get_logger(__name__)

MAX_LABELS = 5


class BloggerPublisher:
    def __init__(self, client_id: str, client_secret: str, blog_id: str, token_file: str):
        self.client_id = client_id
        self.client_secret = client_secret
        self.blog_id = blog_id
        self.token_file = token_file
        self._service = None

    def _get_service(self):
        if self._service is None:
            from .auth import get_credentials
            creds = get_credentials(self.client_id, self.client_secret, self.token_file)
            self._service = build("blogger", "v3", credentials=creds)
        return self._service

    async def publish(self, refined: dict, status: str = "LIVE") -> dict:
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self._publish_sync, refined, status)

    def _publish_sync(self, refined: dict, status: str) -> dict:
        title = refined.get("title", "Untitled")
        body_html = refined.get("body_html", "")
        meta_desc = refined.get("meta_description", "")
        labels_json = refined.get("labels", "[]")
        slug = refined.get("slug", "")

        try:
            labels = json.loads(labels_json)[:MAX_LABELS]
        except Exception:
            labels = []

        content = self._build_content(body_html, meta_desc)

        post_body = {
            "title": title,
            "content": content,
            "labels": labels,
        }

        return self._insert_post(post_body, status)

    def _build_content(self, body_html: str, meta_description: str) -> str:
        if meta_description:
            return (
                f'<meta name="description" content="{meta_description}">\n'
                + body_html
            )
        return body_html

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_fixed(30),
        retry=retry_if_exception_type(HttpError),
        reraise=True,
    )
    def _insert_post(self, post_body: dict, status: str) -> dict:
        service = self._get_service()

        if status == "DRAFT":
            post_body["status"] = "DRAFT"

        result = service.posts().insert(
            blogId=self.blog_id,
            body=post_body,
            isDraft=(status == "DRAFT"),
        ).execute()

        post_id = result.get("id", "")
        url = result.get("url", "")
        logger.info("Post published to Blogger", post_id=post_id, url=url, status=status)
        return {"blogger_post_id": post_id, "blog_url": url, "status": status.lower()}

    async def check_duplicate(self, title: str, existing_slugs: set[str]) -> bool:
        title_slug = sha256_hash(title.lower())
        return title_slug in existing_slugs

    def get_posts_today(self) -> int:
        try:
            service = self._get_service()
            today = datetime.utcnow().strftime("%Y-%m-%dT00:00:00Z")
            result = service.posts().list(
                blogId=self.blog_id,
                startDate=today,
                maxResults=50,
            ).execute()
            posts = result.get("items", [])
            return len(posts)
        except Exception as e:
            logger.warning("Could not get today's post count", error=str(e))
            return 0
