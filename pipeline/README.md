# Autonomous Trend-to-Publish Pipeline

A fully autonomous, 24/7 Python content pipeline that discovers trending topics, crawls source articles, scores quality and SEO, and publishes approved content to Blogger.

## Setup

### 1. Install Python dependencies

```bash
pip install -r pipeline/requirements.txt
python -m playwright install chromium
python -m spacy download en_core_web_sm
```

### 2. Configure credentials

```bash
cp pipeline/.env.example pipeline/.env
# Edit pipeline/.env with your credentials
```

### 3. Initialize the database

```bash
python -m pipeline.main db migrate
```

### 4. Authorize Blogger (first run only)

Running the pipeline the first time will open a browser for Google OAuth. Approve access to your Blogger account. The token is saved to `pipeline/.blogger_token.json` and auto-refreshed.

---

## Running

```bash
# Run the full pipeline once
python -m pipeline.main pipeline run

# Start the 24/7 scheduler (runs every 6 hours, blocks forever)
python -m pipeline.main scheduler start --interval-hours 6

# Check database stats
python -m pipeline.main db stats

# View failures
python -m pipeline.main failures list --stage crawl

# Fetch trends manually
python -m pipeline.main trends fetch --geo US --limit 20

# Crawl a single URL
python -m pipeline.main crawl run --url "https://techcrunch.com/..."

# Analyze an article's quality
python -m pipeline.main quality analyze --article-id 42

# Analyze SEO
python -m pipeline.main seo analyze --article-id 42

# Publish a specific refined article
python -m pipeline.main publish blogger --article-id 42
python -m pipeline.main publish blogger --article-id 42 --draft

# Clean old media cache
python -m pipeline.main cache clean --older-than-days 30
```

---

## Pipeline Flow

```
Trend Discovery (Google Trends + Reddit + RSS)
  → Web Search (DuckDuckGo → 5-10 URLs per trend)
    → Playwright Crawler (stealth, JS rendering)
      → 4-Layer Content Extractor (semantic → readability → jusText → heuristics)
        → Landing Page Filter
          → Quality Scorer (NLP heuristics, min score: 70)
            → SEO Analyzer (min score: 70)
              → Content Refiner (structure, meta, slug, labels)
                → Media Processor (download, WebP conversion)
                  → Blogger Publisher (OAuth2, duplicate check)
                    → SQLite Database (full audit trail)
```

---

## Project Structure

```
pipeline/
├── main.py              CLI entry point (Typer)
├── pipeline.py          Master orchestrator
├── config.py            AppConfig (pydantic-settings)
├── database/            SQLAlchemy models + repository
├── trends/              Google Trends + Reddit + RSS
├── search/              DuckDuckGo search engine
├── crawler/             Playwright async crawler + stealth
├── extractor/           4-layer content extractor
├── quality/             NLP quality scorer
├── seo/                 SEO analyzer
├── refiner/             Content structure refiner
├── media/               Image download + WebP optimizer
├── publisher/           Blogger API v3 publisher
├── scheduler/           APScheduler 24/7 runner
└── utils/               HTTP, text, slug, logger helpers
```

---

## SEO Safety Rules

- Never publish 2 articles from the same source domain per day
- Minimum 6 hours between any two published posts
- Never publish articles with duplicate content hashes
- All published content passes quality score ≥ 70 AND SEO score ≥ 70
- Images must have alt text before publishing
- Slug must be unique across all published posts
- Labels limited to 5 per post
