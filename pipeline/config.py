import os
from pydantic_settings import BaseSettings
from pydantic import Field


class AppConfig(BaseSettings):
    # Blogger OAuth
    blogger_client_id: str = Field(default="", env="BLOGGER_CLIENT_ID")
    blogger_client_secret: str = Field(default="", env="BLOGGER_CLIENT_SECRET")
    blogger_blog_id: str = Field(default="", env="BLOGGER_BLOG_ID")

    # Reddit (optional)
    reddit_client_id: str = Field(default="", env="REDDIT_CLIENT_ID")
    reddit_client_secret: str = Field(default="", env="REDDIT_CLIENT_SECRET")
    reddit_user_agent: str = Field(default="pipeline/1.0", env="REDDIT_USER_AGENT")

    # Pipeline tuning
    pipeline_interval_hours: int = Field(default=6, env="PIPELINE_INTERVAL_HOURS")
    max_trends_per_run: int = Field(default=15, env="MAX_TRENDS_PER_RUN")
    max_urls_per_trend: int = Field(default=5, env="MAX_URLS_PER_TREND")
    min_quality_score: float = Field(default=70.0, env="MIN_QUALITY_SCORE")
    min_seo_score: float = Field(default=70.0, env="MIN_SEO_SCORE")
    max_concurrent_crawlers: int = Field(default=5, env="MAX_CONCURRENT_CRAWLERS")

    # Proxy (optional)
    proxy_url: str = Field(default="", env="PROXY_URL")

    # Geo
    geo_target: str = Field(default="US", env="GEO_TARGET")
    language: str = Field(default="en", env="LANGUAGE")

    # Database — uses its own env var to avoid inheriting the workspace PostgreSQL DATABASE_URL
    pipeline_db_url: str = Field(default="sqlite+aiosqlite:///pipeline/pipeline.db", env="PIPELINE_DB_URL")

    # Paths
    logs_dir: str = Field(default="pipeline/logs", env="LOGS_DIR")
    token_file: str = Field(default="pipeline/.blogger_token.json", env="TOKEN_FILE")

    model_config = {"env_file": "pipeline/.env", "env_file_encoding": "utf-8", "extra": "ignore"}


_config: AppConfig | None = None


def get_config() -> AppConfig:
    global _config
    if _config is None:
        _config = AppConfig()
    return _config
