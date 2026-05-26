from datetime import datetime
from sqlalchemy import (
    Boolean, Column, DateTime, Float, ForeignKey, Integer, Text, String
)
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    pass


class Trend(Base):
    __tablename__ = "trends"

    id = Column(Integer, primary_key=True, autoincrement=True)
    topic = Column(Text, nullable=False)
    source = Column(String(32))
    score = Column(Float)
    geo = Column(String(8))
    discovered_at = Column(DateTime, default=datetime.utcnow)
    status = Column(String(16), default="pending")

    urls = relationship("Url", back_populates="trend")


class Url(Base):
    __tablename__ = "urls"

    id = Column(Integer, primary_key=True, autoincrement=True)
    trend_id = Column(Integer, ForeignKey("trends.id"))
    url = Column(Text, unique=True, nullable=False)
    domain = Column(Text)
    priority = Column(Integer, default=5)
    status = Column(String(16), default="pending")
    discovered_at = Column(DateTime, default=datetime.utcnow)

    trend = relationship("Trend", back_populates="urls")
    crawl_jobs = relationship("CrawlJob", back_populates="url")


class CrawlJob(Base):
    __tablename__ = "crawl_jobs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    url_id = Column(Integer, ForeignKey("urls.id"))
    status = Column(String(16), default="pending")
    raw_html = Column(Text)
    crawled_at = Column(DateTime)
    error = Column(Text)
    retry_count = Column(Integer, default=0)

    url = relationship("Url", back_populates="crawl_jobs")
    extracted_articles = relationship("ExtractedArticle", back_populates="crawl_job")


class ExtractedArticle(Base):
    __tablename__ = "extracted_articles"

    id = Column(Integer, primary_key=True, autoincrement=True)
    crawl_id = Column(Integer, ForeignKey("crawl_jobs.id"))
    title = Column(Text)
    author = Column(Text)
    published_date = Column(Text)
    body_text = Column(Text)
    body_html = Column(Text)
    word_count = Column(Integer)
    is_landing_page = Column(Boolean, default=False)
    content_hash = Column(String(64), unique=True)
    extracted_at = Column(DateTime, default=datetime.utcnow)

    crawl_job = relationship("CrawlJob", back_populates="extracted_articles")
    quality_scores = relationship("QualityScore", back_populates="article")
    seo_scores = relationship("SeoScore", back_populates="article")
    refined_articles = relationship("RefinedArticle", back_populates="article")
    media_assets = relationship("MediaAsset", back_populates="article")


class QualityScore(Base):
    __tablename__ = "quality_scores"

    id = Column(Integer, primary_key=True, autoincrement=True)
    article_id = Column(Integer, ForeignKey("extracted_articles.id"))
    global_score = Column(Float)
    readability = Column(Float)
    structure = Column(Float)
    semantic_rich = Column(Float)
    spam_score = Column(Float)
    word_count_ok = Column(Boolean)
    passed = Column(Boolean)
    scored_at = Column(DateTime, default=datetime.utcnow)

    article = relationship("ExtractedArticle", back_populates="quality_scores")


class SeoScore(Base):
    __tablename__ = "seo_scores"

    id = Column(Integer, primary_key=True, autoincrement=True)
    article_id = Column(Integer, ForeignKey("extracted_articles.id"))
    global_score = Column(Float)
    title_score = Column(Float)
    keyword_density = Column(Float)
    heading_score = Column(Float)
    readability = Column(Float)
    slug_score = Column(Float)
    passed = Column(Boolean)
    scored_at = Column(DateTime, default=datetime.utcnow)

    article = relationship("ExtractedArticle", back_populates="seo_scores")


class RefinedArticle(Base):
    __tablename__ = "refined_articles"

    id = Column(Integer, primary_key=True, autoincrement=True)
    article_id = Column(Integer, ForeignKey("extracted_articles.id"))
    title = Column(Text)
    body_html = Column(Text)
    meta_description = Column(Text)
    slug = Column(Text)
    labels = Column(Text)
    refined_at = Column(DateTime, default=datetime.utcnow)

    article = relationship("ExtractedArticle", back_populates="refined_articles")
    publish_history = relationship("PublishHistory", back_populates="refined_article")


class MediaAsset(Base):
    __tablename__ = "media_assets"

    id = Column(Integer, primary_key=True, autoincrement=True)
    article_id = Column(Integer, ForeignKey("extracted_articles.id"))
    original_url = Column(Text)
    local_path = Column(Text)
    webp_path = Column(Text)
    alt_text = Column(Text)
    file_size = Column(Integer)
    media_type = Column(String(16))
    downloaded_at = Column(DateTime, default=datetime.utcnow)

    article = relationship("ExtractedArticle", back_populates="media_assets")


class PublishHistory(Base):
    __tablename__ = "publish_history"

    id = Column(Integer, primary_key=True, autoincrement=True)
    refined_id = Column(Integer, ForeignKey("refined_articles.id"))
    blogger_post_id = Column(Text, unique=True)
    blog_url = Column(Text)
    status = Column(String(16))
    published_at = Column(DateTime)
    retry_count = Column(Integer, default=0)

    refined_article = relationship("RefinedArticle", back_populates="publish_history")


class Failure(Base):
    __tablename__ = "failures"

    id = Column(Integer, primary_key=True, autoincrement=True)
    stage = Column(String(32))
    reference_id = Column(Integer)
    error_type = Column(Text)
    message = Column(Text)
    traceback = Column(Text)
    failed_at = Column(DateTime, default=datetime.utcnow)
