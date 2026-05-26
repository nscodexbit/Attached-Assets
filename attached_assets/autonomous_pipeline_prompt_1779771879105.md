# AUTONOMOUS TREND-TO-PUBLISH PIPELINE
## Production System Prompt — Python CLI Application

---

## MISSION STATEMENT

Build a fully autonomous, 24/7 Python content pipeline that:
1. **Discovers** trending topics automatically
2. **Searches** the web for relevant source articles on each trend
3. **Crawls & Extracts** full article content from those sources
4. **Refines** the content (readability, structure, SEO) using local NLP
5. **Scores** quality and SEO — rejects anything below threshold
6. **Publishes** approved articles automatically to Blogger
7. **Repeats** on a configurable schedule, forever, unattended

This is NOT a scraper. This is NOT a rewriter. This is an
**autonomous publishing intelligence system** that mimics
a professional editorial team running 24 hours a day.

---

## CORE PIPELINE FLOW

```
[SCHEDULER]
     │
     ▼
[TREND DISCOVERY]          ← Google Trends + Reddit + RSS feeds
     │  topics[]
     ▼
[WEB SEARCH ENGINE]        ← DuckDuckGo / SearXNG (no API key needed)
     │  source_urls[]
     ▼
[CRAWLER ENGINE]           ← Playwright async (JS rendering, stealth)
     │  raw_html[]
     ▼
[CONTENT EXTRACTOR]        ← readability-lxml + jusText + heuristics
     │  article{}
     ▼
[LANDING PAGE FILTER]      ← Reject thin/spam/affiliate pages
     │  valid_article{}
     ▼
[QUALITY SCORER]           ← Local NLP heuristics (min score: 70)
     │  scored_article{}
     ▼
[SEO ANALYZER]             ← Title, keywords, headings, structure
     │  seo_ready_article{}
     ▼
[CONTENT REFINER]          ← Improve flow, formatting, readability
     │  refined_article{}
     ▼
[MEDIA PROCESSOR]          ← Download, optimize, convert to WebP
     │  article_with_media{}
     ▼
[BLOGGER PUBLISHER]        ← OAuth, auto-publish, duplicate check
     │  published_post{}
     ▼
[DATABASE]                 ← Log everything, enable resume
```

---

## TECH STACK — PYTHON ONLY

| Layer              | Technology                                      |
|--------------------|-------------------------------------------------|
| Language           | Python 3.12+                                    |
| CLI                | Typer                                           |
| Async Runtime      | asyncio + aiohttp                               |
| Browser Automation | Playwright (async)                              |
| HTML Parsing       | BeautifulSoup4 + lxml                           |
| Article Extraction | readability-lxml + jusText                      |
| NLP                | spaCy (en_core_web_sm)                          |
| Readability Metric | textstat                                        |
| Image Processing   | Pillow                                          |
| Video Processing   | FFmpeg (subprocess)                             |
| Database           | SQLite + SQLAlchemy (async)                     |
| Trend Discovery    | pytrends + feedparser + PRAW                    |
| Scheduling         | APScheduler                                     |
| Publishing         | Google Blogger API v3 (OAuth2)                  |
| Config             | python-dotenv + pydantic-settings               |
| Logging            | structlog                                       |

**DO NOT USE:** Selenium, LangChain, OpenAI API, paid APIs,
microservices, Docker (initially), heavy ML models.

---

## PROJECT STRUCTURE

```
pipeline/
│
├── main.py                        # CLI entry point (Typer)
├── pipeline.py                    # Master orchestrator
├── config.py                      # AppConfig via pydantic-settings
├── .env                           # Secrets (never commit)
├── requirements.txt
│
├── database/
│   ├── __init__.py
│   ├── models.py                  # SQLAlchemy ORM models
│   ├── repository.py              # All DB read/write operations
│   └── migrations.py             # Schema creation + upgrades
│
├── trends/
│   ├── __init__.py
│   ├── discovery.py               # Aggregate trends from all sources
│   ├── google_trends.py           # pytrends wrapper
│   ├── reddit_trends.py           # PRAW top posts
│   ├── rss_trends.py              # feedparser news feeds
│   └── normalizer.py             # Deduplicate + cluster topics
│
├── search/
│   ├── __init__.py
│   └── engine.py                  # DuckDuckGo/SearXNG search → URLs
│
├── crawler/
│   ├── __init__.py
│   ├── engine.py                  # Playwright async crawler
│   ├── stealth.py                 # Anti-detection setup
│   ├── scroll.py                  # Infinite scroll handler
│   └── pool.py                   # Browser pool + concurrency
│
├── extractor/
│   ├── __init__.py
│   ├── engine.py                  # 4-layer extraction orchestrator
│   ├── semantic.py               # Layer 1: DOM semantic parsing
│   ├── readability_layer.py      # Layer 2: readability-lxml
│   ├── justext_layer.py          # Layer 3: jusText boilerplate removal
│   ├── heuristics.py             # Layer 4: custom rules
│   └── landing_detector.py      # Reject non-article pages
│
├── quality/
│   ├── __init__.py
│   └── scorer.py                  # NLP quality scoring (min 70)
│
├── seo/
│   ├── __init__.py
│   └── analyzer.py               # SEO scoring engine (min 70)
│
├── refiner/
│   ├── __init__.py
│   └── engine.py                  # Local NLP content improvement
│
├── media/
│   ├── __init__.py
│   ├── downloader.py             # Async image/video download
│   ├── optimizer.py              # Pillow WebP conversion
│   └── namer.py                  # SEO-safe filenames + alt text
│
├── publisher/
│   ├── __init__.py
│   ├── blogger.py                # Blogger API v3 publisher
│   └── auth.py                   # OAuth2 flow + token refresh
│
├── scheduler/
│   ├── __init__.py
│   └── runner.py                  # APScheduler 24/7 loop
│
└── utils/
    ├── __init__.py
    ├── http.py                    # aiohttp session + retry
    ├── text.py                    # Text helpers
    ├── slug.py                    # URL slug generator
    └── logger.py                 # structlog setup
```

---

## DATABASE SCHEMA

```sql
-- Discovered trends
CREATE TABLE trends (
    id          INTEGER PRIMARY KEY,
    topic       TEXT NOT NULL,
    source      TEXT,              -- 'google'|'reddit'|'rss'
    score       REAL,
    geo         TEXT,
    discovered_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    status      TEXT DEFAULT 'pending'  -- pending|processing|done|failed
);

-- URLs found for each trend
CREATE TABLE urls (
    id          INTEGER PRIMARY KEY,
    trend_id    INTEGER REFERENCES trends(id),
    url         TEXT UNIQUE NOT NULL,
    domain      TEXT,
    priority    INTEGER DEFAULT 5,
    status      TEXT DEFAULT 'pending',
    discovered_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- Crawled raw HTML
CREATE TABLE crawl_jobs (
    id          INTEGER PRIMARY KEY,
    url_id      INTEGER REFERENCES urls(id),
    status      TEXT DEFAULT 'pending',  -- pending|success|failed|skipped
    raw_html    TEXT,
    crawled_at  DATETIME,
    error       TEXT,
    retry_count INTEGER DEFAULT 0
);

-- Extracted article content
CREATE TABLE extracted_articles (
    id          INTEGER PRIMARY KEY,
    crawl_id    INTEGER REFERENCES crawl_jobs(id),
    title       TEXT,
    author      TEXT,
    published_date TEXT,
    body_text   TEXT,
    body_html   TEXT,
    word_count  INTEGER,
    is_landing_page BOOLEAN DEFAULT FALSE,
    content_hash TEXT UNIQUE,      -- SHA256 for deduplication
    extracted_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- Quality scores
CREATE TABLE quality_scores (
    id              INTEGER PRIMARY KEY,
    article_id      INTEGER REFERENCES extracted_articles(id),
    global_score    REAL,
    readability     REAL,
    structure       REAL,
    semantic_rich   REAL,
    spam_score      REAL,
    word_count_ok   BOOLEAN,
    passed          BOOLEAN,
    scored_at       DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- SEO scores
CREATE TABLE seo_scores (
    id              INTEGER PRIMARY KEY,
    article_id      INTEGER REFERENCES extracted_articles(id),
    global_score    REAL,
    title_score     REAL,
    keyword_density REAL,
    heading_score   REAL,
    readability     REAL,
    slug_score      REAL,
    passed          BOOLEAN,
    scored_at       DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- Refined articles (post-NLP)
CREATE TABLE refined_articles (
    id              INTEGER PRIMARY KEY,
    article_id      INTEGER REFERENCES extracted_articles(id),
    title           TEXT,
    body_html       TEXT,
    meta_description TEXT,
    slug            TEXT,
    labels          TEXT,          -- JSON array
    refined_at      DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- Downloaded media
CREATE TABLE media_assets (
    id          INTEGER PRIMARY KEY,
    article_id  INTEGER REFERENCES extracted_articles(id),
    original_url TEXT,
    local_path  TEXT,
    webp_path   TEXT,
    alt_text    TEXT,
    file_size   INTEGER,
    media_type  TEXT,              -- 'image'|'video'
    downloaded_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- Publish history
CREATE TABLE publish_history (
    id              INTEGER PRIMARY KEY,
    refined_id      INTEGER REFERENCES refined_articles(id),
    blogger_post_id TEXT UNIQUE,
    blog_url        TEXT,
    status          TEXT,          -- 'published'|'draft'|'failed'
    published_at    DATETIME,
    retry_count     INTEGER DEFAULT 0
);

-- Error log
CREATE TABLE failures (
    id          INTEGER PRIMARY KEY,
    stage       TEXT,              -- trend|crawl|extract|quality|seo|publish
    reference_id INTEGER,
    error_type  TEXT,
    message     TEXT,
    traceback   TEXT,
    failed_at   DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

---

## MODULE SPECIFICATIONS

### 1. TREND DISCOVERY (`trends/discovery.py`)

**Goal:** Return a ranked, deduplicated list of trending topics.

**Sources (no paid API keys required):**
- `pytrends` — Google Trends (geo-targeted, category-filtered)
- `PRAW` — Reddit rising/hot posts (r/news, r/technology, r/worldnews)
- `feedparser` — RSS from BBC, Reuters, TechCrunch, HN

**Logic:**
```
for each source:
    fetch raw topics
    normalize (lowercase, strip punctuation, remove stopwords)
    score by freshness + engagement signal

cluster similar topics (cosine similarity via TF-IDF)
deduplicate within 85% similarity threshold
sort by combined score DESC
return top N topics
```

**Output:**
```python
[
  {"topic": "quantum computing breakthrough", "score": 0.91, "source": "google"},
  {"topic": "GPT-5 release date",            "score": 0.87, "source": "reddit"},
]
```

---

### 2. WEB SEARCH ENGINE (`search/engine.py`)

**Goal:** Given a topic, return 5–10 source article URLs.

**Method:** Async DuckDuckGo HTML search (no API key).
Fallback: SearXNG self-hosted instance.

**Filters:**
- Skip: YouTube, Pinterest, Amazon, social media, forums
- Prefer: News domains, `.com/.org/.net` editorial sites
- Check: `robots.txt` compliance before queuing

**Output:**
```python
[
  "https://techcrunch.com/2025/...",
  "https://theverge.com/2025/...",
]
```

---

### 3. CRAWLER ENGINE (`crawler/engine.py`)

**Goal:** Render JS-heavy pages and return clean HTML.

**Setup:**
```python
playwright.chromium.launch(
    headless=True,
    args=[
        "--no-sandbox",
        "--disable-blink-features=AutomationControlled",
        "--disable-dev-shm-usage",
    ]
)
```

**Stealth behaviors:**
- Rotate user agents from a curated list of 50+ real Chrome UAs
- Randomize viewport: 1280–1920 × 720–1080
- Random delay: 1.5–4.5 seconds between requests
- Simulate mouse movement before extraction
- Block: images, fonts, analytics (to speed up + reduce fingerprint)
- Persist cookies per domain session

**Concurrency:** Semaphore-limited to `MAX_CONCURRENT` (default: 5)

**Retry:** Exponential backoff — 3 attempts, 2×/4×/8s delays

**Output:** Raw HTML string per URL

---

### 4. CONTENT EXTRACTOR (`extractor/engine.py`)

**4-layer strategy:**

| Layer | Tool             | Purpose                        |
|-------|------------------|--------------------------------|
| 1     | BeautifulSoup4   | Semantic tags: `<article>`, `<main>` |
| 2     | readability-lxml | Mozilla Readability algorithm  |
| 3     | jusText          | Boilerplate paragraph removal  |
| 4     | Custom heuristics| Fallback + merge best result   |

**Extracted fields:**
```python
{
  "title":      str,
  "author":     str | None,
  "date":       str | None,
  "body_text":  str,           # Plain text
  "body_html":  str,           # Cleaned HTML
  "word_count": int,
  "images":     list[dict],    # {url, alt, srcset}
  "headings":   list[str],
}
```

**Rejection criteria (Landing Page Detector):**
- `word_count < 300` → reject
- `cta_button_count > 5` → reject
- `text_to_link_ratio < 0.3` → reject
- `h1_count == 0` → reject
- `paragraph_count < 3` → reject

---

### 5. QUALITY SCORER (`quality/scorer.py`)

**No AI. No fake detectors. Pure NLP heuristics.**

| Signal              | Tool/Method                         | Weight |
|---------------------|-------------------------------------|--------|
| Readability (FK)    | textstat.flesch_reading_ease()      | 20%    |
| Sentence diversity  | spaCy — unique sentence structures  | 15%    |
| Semantic richness   | Unique lemma ratio                  | 15%    |
| Structure score     | H2/H3 hierarchy, paragraph balance  | 15%    |
| Factual density     | Named entity count per 100 words    | 15%    |
| Keyword stuffing    | Top-5 term frequency variance       | 10%    |
| Spam signals        | Regex: buy/click/free/limited-time  | 10%    |

**Threshold:** `global_quality_score >= 70` to proceed.
(Articles scoring 60–69 go to a review queue. Under 60 = discard.)

---

### 6. SEO ANALYZER (`seo/analyzer.py`)

| Signal              | Check                                        | Weight |
|---------------------|----------------------------------------------|--------|
| Title               | 50–65 chars, contains primary keyword        | 20%    |
| Meta description    | 140–160 chars, unique, no keyword stuffing   | 15%    |
| Keyword density     | Primary keyword: 0.5%–2.5%                  | 15%    |
| Heading hierarchy   | H1 → H2 → H3, no skips                      | 15%    |
| Readability         | Flesch > 50 for general audience             | 10%    |
| Paragraph structure | Avg 3–5 sentences per paragraph              | 10%    |
| Image alt text      | All images have descriptive alt              | 10%    |
| Slug quality        | Lowercase, hyphenated, keyword-rich, < 70ch  | 5%     |

**Threshold:** `seo_score >= 70` to proceed.

---

### 7. CONTENT REFINER (`refiner/engine.py`)

**Goal:** Improve structure + readability. NOT rewriting. NOT spinning.

**What it does:**
- Split run-on sentences (spaCy sentence boundary detection)
- Normalize heading levels (H2 → H3 where appropriate)
- Add `<p>` tags to orphaned text blocks
- Generate a clean meta description from the first 2 sentences
- Generate SEO slug from title (lowercase, hyphen, no stopwords)
- Suggest Blogger labels from extracted NER (GPE, ORG, TOPIC)
- Wrap code blocks in `<pre><code>` tags
- Remove duplicate paragraphs (content_hash comparison)

**What it does NOT do:**
- Reword sentences
- Replace synonyms
- Reorder arguments
- Change factual content

---

### 8. MEDIA PROCESSOR (`media/`)

**Async pipeline:**
```
extract img src/srcset from body_html
    → filter duplicates, skip tracking pixels (<5KB)
    → async download (aiohttp, max 10 concurrent)
    → validate MIME type (image/jpeg, image/png, image/webp)
    → Pillow: resize if width > 1200px
    → Pillow: convert to WebP (quality=82)
    → generate SEO filename: {slug}-{index}.webp
    → generate alt text: title + context noun phrase (spaCy)
    → upload to Blogger media or embed as base64
```

---

### 9. BLOGGER PUBLISHER (`publisher/blogger.py`)

**Auth:** OAuth2 via `google-auth-oauthlib`.
Token stored in `.blogger_token.json` — auto-refreshed.

**Post structure:**
```python
{
  "title":   refined_title,
  "content": refined_body_html,       # Full HTML with media
  "labels":  ["AI", "Technology"],    # From NER
  "status":  "LIVE",                  # or "DRAFT"
}
```

**Duplicate prevention:** SHA256 hash of title stored in DB.
Before publishing: check `publish_history` for existing hash.

**Retry:** 3 attempts with 30s/60s/120s backoff on 5xx errors.

---

### 10. SCHEDULER (`scheduler/runner.py`)

**APScheduler — runs forever:**

```python
scheduler.add_job(
    run_full_pipeline,
    trigger=IntervalTrigger(hours=6),  # configurable
    id="main_pipeline",
    max_instances=1,                   # never overlap
    misfire_grace_time=300,
)
```

**Pipeline run order:**
```
trends.discover()
  → search.find_urls(topics)
    → crawler.fetch(urls)
      → extractor.extract(html)
        → quality.score(article)    → discard if < 70
          → seo.analyze(article)   → discard if < 70
            → refiner.refine(article)
              → media.process(article)
                → publisher.publish(article)
                  → db.log_result()
```

**Each step:** Wrapped in try/except → failures logged to `failures` table → pipeline continues to next URL.

---

## CLI COMMANDS (Typer)

```bash
# Run full pipeline once immediately
python main.py pipeline run

# Start 24/7 scheduler (blocks forever)
python main.py scheduler start --interval-hours 6

# Run individual stages
python main.py trends fetch --geo US --limit 20
python main.py crawl run --url "https://example.com/article"
python main.py extract process --crawl-id 42
python main.py quality analyze --article-id 42
python main.py seo analyze --article-id 42
python main.py publish blogger --article-id 42 --draft

# Database
python main.py db migrate
python main.py db stats

# Maintenance
python main.py cache clean --older-than-days 30
python main.py failures list --stage crawl
python main.py failures retry --stage publish
```

---

## ENVIRONMENT CONFIGURATION (`.env`)

```env
# Blogger OAuth
BLOGGER_CLIENT_ID=your_client_id
BLOGGER_CLIENT_SECRET=your_client_secret
BLOGGER_BLOG_ID=your_blog_id

# Reddit (optional, for trend discovery)
REDDIT_CLIENT_ID=your_reddit_id
REDDIT_CLIENT_SECRET=your_reddit_secret
REDDIT_USER_AGENT=pipeline/1.0

# Pipeline tuning
PIPELINE_INTERVAL_HOURS=6
MAX_TRENDS_PER_RUN=15
MAX_URLS_PER_TREND=5
MIN_QUALITY_SCORE=70
MIN_SEO_SCORE=70
MAX_CONCURRENT_CRAWLERS=5

# Proxy (optional)
PROXY_URL=http://user:pass@proxy.example.com:8080

# Geo
GEO_TARGET=US
LANGUAGE=en
```

---

## ERROR HANDLING STRATEGY

```
Every stage follows this contract:

try:
    result = await stage.run(input)
    await db.mark_success(job_id, result)
    return result

except RateLimitError:
    await asyncio.sleep(exponential_backoff(attempt))
    raise  # trigger retry

except ExtractionFailedError:
    await db.log_failure(stage="extract", ...)
    return None  # skip this URL, continue pipeline

except PublishError:
    await db.log_failure(stage="publish", ...)
    await db.mark_for_retry(article_id)

except Exception as e:
    await db.log_failure(stage=stage_name, error=e)
    logger.error("Unexpected failure", exc_info=True)
    # pipeline continues to next item
```

**No single failure kills the pipeline.**

---

## LOGGING STRATEGY (structlog)

```python
# Every log line is structured JSON:
{
  "timestamp": "2025-05-26T14:22:01Z",
  "level":     "info",
  "stage":     "crawler",
  "url":       "https://techcrunch.com/...",
  "duration_ms": 1240,
  "status":    "success",
  "word_count": 1823
}
```

Log files: `logs/pipeline-YYYY-MM-DD.log`
Rotate: daily, keep 30 days.
Console: human-readable (colorized via structlog ConsoleRenderer).

---

## SEO SAFETY RULES

- Never publish 2 articles from the same source domain per day
- Minimum 6 hours between any two published posts
- Never publish articles with duplicate content hashes
- All published content passes quality + SEO threshold
- Images must have alt text before publishing
- Slug must be unique across all published posts
- Labels limited to 5 per post (avoids Blogger spam flags)

---

## SCALABILITY ROADMAP

```
Phase 1 (now):
  Single machine, SQLite, local Playwright, 4–6 posts/day

Phase 2 (growth):
  PostgreSQL, Redis job queue (Celery), multiple blog targets,
  multiple niches run in parallel

Phase 3 (scale):
  Dockerized services, distributed crawlers,
  lightweight LLM for refinement (local Ollama),
  dashboard UI (FastAPI + React)
```

---

## REQUIREMENTS FILE

```txt
# requirements.txt
playwright==1.44.0
aiohttp==3.9.5
beautifulsoup4==4.12.3
lxml==5.2.1
readability-lxml==0.8.1
justext==3.0.0
spacy==3.7.4
textstat==0.7.3
pytrends==4.9.2
praw==7.7.1
feedparser==6.0.11
Pillow==10.3.0
SQLAlchemy[asyncio]==2.0.30
aiosqlite==0.20.0
typer[all]==0.12.3
structlog==24.1.0
APScheduler==3.10.4
google-auth-oauthlib==1.2.0
google-api-python-client==2.131.0
python-dotenv==1.0.1
pydantic-settings==2.2.1
httpx==0.27.0
tenacity==8.3.0
```

---

*Generate production-level, fully async Python code for each module above.
DO NOT simplify. DO NOT use toy examples. Handle all edge cases.
Every module must be independently testable and resumable on failure.*
