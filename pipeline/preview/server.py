import asyncio
import json
import webbrowser
from http.server import HTTPServer, BaseHTTPRequestHandler
from typing import Optional
from ..utils.logger import get_logger

logger = get_logger(__name__)

_PREVIEW_HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title} — Pipeline Preview</title>
<style>
  :root {{
    --bg: #0f1117;
    --surface: #1a1d27;
    --border: #2a2d3e;
    --text: #e2e4ed;
    --muted: #8b8fa8;
    --accent: #6c63ff;
    --green: #22c55e;
    --yellow: #f59e0b;
    --red: #ef4444;
    --blue: #3b82f6;
    --font: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    --mono: "JetBrains Mono", "Fira Code", Consolas, monospace;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    background: var(--bg);
    color: var(--text);
    font-family: var(--font);
    line-height: 1.7;
    font-size: 16px;
  }}

  /* ── Top bar ── */
  .topbar {{
    position: sticky;
    top: 0;
    z-index: 100;
    background: rgba(15, 17, 23, 0.92);
    backdrop-filter: blur(12px);
    border-bottom: 1px solid var(--border);
    padding: 12px 24px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
    flex-wrap: wrap;
  }}
  .topbar-left {{ display: flex; align-items: center; gap: 12px; }}
  .badge {{
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 4px 10px;
    border-radius: 20px;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.5px;
    text-transform: uppercase;
  }}
  .badge-preview {{ background: rgba(108,99,255,0.15); color: var(--accent); border: 1px solid rgba(108,99,255,0.3); }}
  .badge-passed {{ background: rgba(34,197,94,0.12); color: var(--green); border: 1px solid rgba(34,197,94,0.25); }}
  .badge-failed {{ background: rgba(239,68,68,0.12); color: var(--red); border: 1px solid rgba(239,68,68,0.25); }}
  .badge-review {{ background: rgba(245,158,11,0.12); color: var(--yellow); border: 1px solid rgba(245,158,11,0.25); }}
  .score-chip {{
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 4px 10px;
    border-radius: 6px;
    font-size: 12px;
    font-weight: 600;
    background: var(--surface);
    border: 1px solid var(--border);
    color: var(--muted);
  }}
  .score-chip .val {{ color: var(--text); font-size: 14px; }}
  .score-chip.good .val {{ color: var(--green); }}
  .score-chip.warn .val {{ color: var(--yellow); }}
  .score-chip.bad .val {{ color: var(--red); }}
  .topbar-right {{ display: flex; align-items: center; gap: 10px; }}
  .btn {{
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 7px 16px;
    border-radius: 8px;
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
    text-decoration: none;
    border: none;
    transition: opacity 0.15s, transform 0.1s;
  }}
  .btn:active {{ transform: scale(0.97); }}
  .btn-publish {{
    background: var(--accent);
    color: #fff;
  }}
  .btn-publish:hover {{ opacity: 0.88; }}
  .btn-draft {{
    background: var(--surface);
    color: var(--text);
    border: 1px solid var(--border);
  }}
  .btn-draft:hover {{ border-color: var(--accent); color: var(--accent); }}
  .btn-discard {{
    background: rgba(239,68,68,0.08);
    color: var(--red);
    border: 1px solid rgba(239,68,68,0.2);
  }}
  .btn-discard:hover {{ background: rgba(239,68,68,0.15); }}

  /* ── Layout ── */
  .layout {{
    display: grid;
    grid-template-columns: 1fr 300px;
    gap: 0;
    min-height: calc(100vh - 57px);
  }}

  /* ── Article ── */
  .article-pane {{
    padding: 48px;
    max-width: 780px;
    border-right: 1px solid var(--border);
  }}
  .article-meta {{
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
    margin-bottom: 20px;
  }}
  .meta-chip {{
    font-size: 11px;
    color: var(--muted);
    background: var(--surface);
    border: 1px solid var(--border);
    padding: 3px 9px;
    border-radius: 4px;
  }}
  .article-title {{
    font-size: 32px;
    font-weight: 700;
    line-height: 1.25;
    color: var(--text);
    margin-bottom: 12px;
    letter-spacing: -0.5px;
  }}
  .article-desc {{
    font-size: 15px;
    color: var(--muted);
    border-left: 3px solid var(--accent);
    padding-left: 14px;
    margin-bottom: 32px;
    line-height: 1.6;
    font-style: italic;
  }}
  .article-body {{ color: var(--text); }}
  .article-body h1,
  .article-body h2,
  .article-body h3,
  .article-body h4 {{
    color: var(--text);
    line-height: 1.3;
    margin: 32px 0 12px;
    font-weight: 700;
  }}
  .article-body h1 {{ font-size: 26px; }}
  .article-body h2 {{ font-size: 22px; border-bottom: 1px solid var(--border); padding-bottom: 8px; }}
  .article-body h3 {{ font-size: 18px; }}
  .article-body p {{ margin-bottom: 16px; color: #c8cad8; }}
  .article-body a {{ color: var(--accent); text-decoration: none; }}
  .article-body a:hover {{ text-decoration: underline; }}
  .article-body ul, .article-body ol {{ padding-left: 24px; margin-bottom: 16px; }}
  .article-body li {{ margin-bottom: 6px; color: #c8cad8; }}
  .article-body blockquote {{
    border-left: 3px solid var(--accent);
    padding: 12px 20px;
    background: var(--surface);
    border-radius: 0 6px 6px 0;
    margin: 20px 0;
    color: var(--muted);
    font-style: italic;
  }}
  .article-body pre {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 16px 20px;
    overflow-x: auto;
    margin: 20px 0;
  }}
  .article-body code {{
    font-family: var(--mono);
    font-size: 13px;
    color: #a78bfa;
  }}
  .article-body img {{
    max-width: 100%;
    border-radius: 8px;
    margin: 16px 0;
    border: 1px solid var(--border);
  }}

  /* ── Sidebar ── */
  .sidebar {{
    padding: 24px;
    overflow-y: auto;
    position: sticky;
    top: 57px;
    height: calc(100vh - 57px);
  }}
  .sidebar-section {{ margin-bottom: 28px; }}
  .sidebar-section h3 {{
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1px;
    text-transform: uppercase;
    color: var(--muted);
    margin-bottom: 12px;
  }}
  .score-row {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 7px 0;
    border-bottom: 1px solid var(--border);
    font-size: 13px;
  }}
  .score-row:last-child {{ border-bottom: none; }}
  .score-row .label {{ color: var(--muted); text-transform: capitalize; }}
  .score-row .value {{ font-weight: 600; }}
  .value.good {{ color: var(--green); }}
  .value.warn {{ color: var(--yellow); }}
  .value.bad {{ color: var(--red); }}
  .score-bar-wrap {{
    height: 4px;
    background: var(--border);
    border-radius: 2px;
    margin-top: 4px;
    overflow: hidden;
  }}
  .score-bar {{
    height: 100%;
    border-radius: 2px;
    transition: width 0.6s ease;
  }}
  .bar-good {{ background: var(--green); }}
  .bar-warn {{ background: var(--yellow); }}
  .bar-bad {{ background: var(--red); }}
  .label-list {{ display: flex; flex-wrap: wrap; gap: 6px; }}
  .label-tag {{
    font-size: 11px;
    padding: 3px 9px;
    border-radius: 20px;
    background: rgba(108,99,255,0.12);
    color: var(--accent);
    border: 1px solid rgba(108,99,255,0.25);
  }}
  .slug-box {{
    font-family: var(--mono);
    font-size: 11px;
    color: var(--muted);
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 6px;
    padding: 8px 10px;
    word-break: break-all;
  }}

  /* ── Toast ── */
  .toast {{
    position: fixed;
    bottom: 24px;
    right: 24px;
    padding: 12px 20px;
    border-radius: 8px;
    font-size: 14px;
    font-weight: 600;
    color: #fff;
    z-index: 999;
    transform: translateY(80px);
    opacity: 0;
    transition: all 0.3s cubic-bezier(0.175, 0.885, 0.32, 1.275);
    pointer-events: none;
  }}
  .toast.show {{
    transform: translateY(0);
    opacity: 1;
  }}
  .toast-success {{ background: #16a34a; }}
  .toast-info {{ background: var(--accent); }}
  .toast-error {{ background: #dc2626; }}
</style>
</head>
<body>

<div class="topbar">
  <div class="topbar-left">
    <span class="badge badge-preview">Preview</span>
    <span class="score-chip {quality_class}">
      Quality <span class="val">{quality_score}</span>
    </span>
    <span class="score-chip {seo_class}">
      SEO <span class="val">{seo_score}</span>
    </span>
    <span class="badge {status_badge}">{status_text}</span>
  </div>
  <div class="topbar-right">
    <button class="btn btn-discard" onclick="doAction('discard')">✕ Discard</button>
    <button class="btn btn-draft" onclick="doAction('draft')">⬚ Save Draft</button>
    <button class="btn btn-publish" onclick="doAction('publish')">⬆ Publish Now</button>
  </div>
</div>

<div class="layout">
  <div class="article-pane">
    <div class="article-meta">
      <span class="meta-chip">Article #{article_id}</span>
      <span class="meta-chip">{word_count} words</span>
      {author_chip}
      {date_chip}
    </div>
    <h1 class="article-title">{title}</h1>
    {meta_desc_block}
    <div class="article-body">
      {body_html}
    </div>
  </div>

  <div class="sidebar">
    <div class="sidebar-section">
      <h3>Quality Signals</h3>
      {quality_rows}
    </div>

    <div class="sidebar-section">
      <h3>SEO Signals</h3>
      {seo_rows}
    </div>

    <div class="sidebar-section">
      <h3>Labels</h3>
      <div class="label-list">{label_tags}</div>
    </div>

    <div class="sidebar-section">
      <h3>URL Slug</h3>
      <div class="slug-box">/{slug}/</div>
    </div>

    <div class="sidebar-section">
      <h3>Source</h3>
      <div class="slug-box" style="font-size:10px">{source_url}</div>
    </div>
  </div>
</div>

<div class="toast" id="toast"></div>

<script>
function showToast(msg, type) {{
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.className = 'toast toast-' + type + ' show';
  setTimeout(() => t.classList.remove('show'), 3000);
}}

function doAction(action) {{
  const labels = {{
    publish: ['Publishing…', 'Published to Blogger!', 'publish'],
    draft:   ['Saving draft…', 'Saved as draft!', 'info'],
    discard: ['Discarding…', 'Article discarded.', 'error'],
  }}[action];
  showToast(labels[0], 'info');
  fetch('/action', {{
    method: 'POST',
    headers: {{ 'Content-Type': 'application/json' }},
    body: JSON.stringify({{ action, article_id: {article_id} }})
  }})
  .then(r => r.json())
  .then(d => {{
    if (d.ok) {{
      showToast(labels[1], action === 'discard' ? 'error' : 'success');
      if (action !== 'discard') {{
        setTimeout(() => window.location.href = '/done?action=' + action + '&url=' + encodeURIComponent(d.url || ''), 2000);
      }} else {{
        setTimeout(() => window.location.href = '/done?action=discard', 1500);
      }}
    }} else {{
      showToast('Error: ' + (d.error || 'Unknown'), 'error');
    }}
  }})
  .catch(e => showToast('Request failed: ' + e, 'error'));
}}
</script>
</body>
</html>"""

_DONE_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Done — Pipeline Preview</title>
<style>
  body {{ background:#0f1117; color:#e2e4ed; font-family:sans-serif;
    display:flex; align-items:center; justify-content:center;
    min-height:100vh; margin:0; text-align:center; flex-direction:column; gap:16px; }}
  .icon {{ font-size:56px; }}
  h1 {{ font-size:28px; font-weight:700; }}
  p {{ color:#8b8fa8; font-size:15px; }}
  a {{ color:#6c63ff; text-decoration:none; font-weight:600; }}
  a:hover {{ text-decoration:underline; }}
</style>
</head>
<body>
  <div class="icon">{icon}</div>
  <h1>{heading}</h1>
  <p>{message}</p>
  {link}
  <p style="margin-top:24px;font-size:13px;color:#555">You can close this window or press Ctrl+C in the terminal to stop the server.</p>
</body>
</html>"""


def _score_class(score) -> str:
    try:
        v = float(score)
        if v >= 70:
            return "good"
        if v >= 55:
            return "warn"
        return "bad"
    except Exception:
        return "bad"


def _score_bar_class(score) -> str:
    return {"good": "bar-good", "warn": "bar-warn", "bad": "bar-bad"}[_score_class(score)]


def _render_score_rows(score_dict: dict) -> str:
    skip = {"passed", "review_queue", "word_count_ok", "primary_keyword", "suggested_slug", "scored_at"}
    rows = []
    for k, v in score_dict.items():
        if k in skip:
            continue
        try:
            pct = float(v)
            cls = _score_class(pct)
            bar_cls = _score_bar_class(pct)
            label = k.replace("_", " ").replace("score", "").strip().title()
            rows.append(f"""
<div class="score-row">
  <span class="label">{label}</span>
  <span class="value {cls}">{pct:.1f}</span>
</div>
<div class="score-bar-wrap"><div class="score-bar {bar_cls}" style="width:{min(100,pct):.0f}%"></div></div>
""")
        except (TypeError, ValueError):
            pass
    return "".join(rows)


def build_preview_html(article_data: dict, refined_data: dict, quality_data: dict, seo_data: dict) -> str:
    title = refined_data.get("title") or article_data.get("title") or "Untitled"
    body_html = refined_data.get("body_html") or article_data.get("body_html") or ""
    meta_desc = refined_data.get("meta_description") or ""
    slug = refined_data.get("slug") or ""
    labels_raw = refined_data.get("labels") or "[]"
    word_count = article_data.get("word_count") or 0
    author = article_data.get("author") or ""
    date = article_data.get("published_date") or ""
    source_url = article_data.get("source_url") or ""
    article_id = article_data.get("id") or 0

    try:
        labels = json.loads(labels_raw) if isinstance(labels_raw, str) else labels_raw
    except Exception:
        labels = []

    q_score = quality_data.get("global_score", 0)
    s_score = seo_data.get("global_score", 0)
    q_passed = quality_data.get("passed", False)
    s_passed = seo_data.get("passed", False)

    if q_passed and s_passed:
        status_badge = "badge-passed"
        status_text = "✓ Ready to publish"
    elif not q_passed or not s_passed:
        status_badge = "badge-failed"
        status_text = "✕ Below threshold"
    else:
        status_badge = "badge-review"
        status_text = "~ Review needed"

    author_chip = f'<span class="meta-chip">By {author}</span>' if author else ""
    date_chip = f'<span class="meta-chip">{date}</span>' if date else ""
    meta_desc_block = f'<p class="article-desc">{meta_desc}</p>' if meta_desc else ""
    label_tags = "".join(f'<span class="label-tag">{l}</span>' for l in labels) if labels else '<span style="color:var(--muted);font-size:12px">No labels</span>'

    return _PREVIEW_HTML_TEMPLATE.format(
        title=title,
        article_id=article_id,
        word_count=f"{word_count:,}",
        author_chip=author_chip,
        date_chip=date_chip,
        meta_desc_block=meta_desc_block,
        body_html=body_html,
        quality_class=_score_class(q_score),
        quality_score=f"{q_score:.1f}",
        seo_class=_score_class(s_score),
        seo_score=f"{s_score:.1f}",
        status_badge=status_badge,
        status_text=status_text,
        quality_rows=_render_score_rows(quality_data),
        seo_rows=_render_score_rows(seo_data),
        label_tags=label_tags,
        slug=slug,
        source_url=source_url or "Unknown",
    )


class _PreviewHandler(BaseHTTPRequestHandler):
    html: str = ""
    article_id: int = 0
    publisher = None
    refined_data: dict = {}
    result: dict = {}
    done: bool = False

    def log_message(self, format, *args):
        pass

    def do_GET(self):
        if self.path == "/" or self.path.startswith("/?"):
            self._send_html(self.html)
        elif self.path.startswith("/done"):
            from urllib.parse import urlparse, parse_qs
            params = parse_qs(urlparse(self.path).query)
            action = (params.get("action") or ["unknown"])[0]
            url = (params.get("url") or [""])[0]
            if action == "publish":
                icon, heading, msg = "🎉", "Published!", "Your article is now live on Blogger."
                link = f'<a href="{url}" target="_blank">View on Blogger →</a>' if url else ""
            elif action == "draft":
                icon, heading, msg = "📝", "Saved as Draft", "The article has been saved as a draft in Blogger."
                link = f'<a href="{url}" target="_blank">View Draft →</a>' if url else ""
            else:
                icon, heading, msg, link = "🗑️", "Discarded", "The article was discarded.", ""
            self._send_html(_DONE_HTML.format(icon=icon, heading=heading, message=msg, link=link))
            self.__class__.done = True
        else:
            self._send_text(404, "Not found")

    def do_POST(self):
        if self.path == "/action":
            length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(length)
            try:
                data = json.loads(body)
                action = data.get("action")
                result = self._handle_action(action)
                resp = json.dumps(result).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(resp)))
                self.end_headers()
                self.wfile.write(resp)
            except Exception as e:
                err = json.dumps({"ok": False, "error": str(e)}).encode()
                self.send_response(500)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(err)))
                self.end_headers()
                self.wfile.write(err)
        else:
            self._send_text(404, "Not found")

    def _handle_action(self, action: str) -> dict:
        if action in ("publish", "draft") and self.__class__.publisher:
            import asyncio
            status = "LIVE" if action == "publish" else "DRAFT"
            loop = asyncio.new_event_loop()
            try:
                result = loop.run_until_complete(
                    self.__class__.publisher.publish(self.__class__.refined_data, status=status)
                )
                self.__class__.result = result
                return {"ok": True, "url": result.get("blog_url", "")}
            finally:
                loop.close()
        elif action == "discard":
            self.__class__.result = {"action": "discarded"}
            return {"ok": True}
        else:
            return {"ok": True, "url": ""}

    def _send_html(self, html: str) -> None:
        enc = html.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(enc)))
        self.end_headers()
        self.wfile.write(enc)

    def _send_text(self, code: int, text: str) -> None:
        enc = text.encode()
        self.send_response(code)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(enc)))
        self.end_headers()
        self.wfile.write(enc)


def start_preview_server(
    html: str,
    article_id: int,
    publisher=None,
    refined_data: dict = None,
    port: int = 7777,
    open_browser: bool = True,
) -> dict:
    _PreviewHandler.html = html
    _PreviewHandler.article_id = article_id
    _PreviewHandler.publisher = publisher
    _PreviewHandler.refined_data = refined_data or {}
    _PreviewHandler.result = {}
    _PreviewHandler.done = False

    server = HTTPServer(("localhost", port), _PreviewHandler)
    url = f"http://localhost:{port}/"

    if open_browser:
        webbrowser.open(url)

    logger.info("Preview server started", url=url, article_id=article_id)

    try:
        while not _PreviewHandler.done:
            server.handle_request()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        logger.info("Preview server stopped")

    return _PreviewHandler.result
