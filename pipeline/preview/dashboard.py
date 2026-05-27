"""
Multi-article preview dashboard — shows all refined articles in a grid,
with individual article preview pages served at /article/<id>.
"""
import json
from http.server import HTTPServer, BaseHTTPRequestHandler
import webbrowser
from ..utils.logger import get_logger

logger = get_logger(__name__)

_DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Pipeline Dashboard</title>
<style>
:root{{
  --bg:#0f1117;--surface:#1a1d27;--border:#2a2d3e;--text:#e2e4ed;
  --muted:#8b8fa8;--accent:#6c63ff;--green:#22c55e;--yellow:#f59e0b;--red:#ef4444;
  --font:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;
}}
*{{box-sizing:border-box;margin:0;padding:0}}
body{{background:var(--bg);color:var(--text);font-family:var(--font);min-height:100vh}}
.topbar{{
  background:rgba(15,17,23,.95);border-bottom:1px solid var(--border);
  padding:14px 28px;display:flex;align-items:center;justify-content:space-between;
  position:sticky;top:0;z-index:50;backdrop-filter:blur(12px)
}}
.topbar h1{{font-size:18px;font-weight:700;letter-spacing:-0.3px}}
.topbar h1 span{{color:var(--accent)}}
.stats{{display:flex;gap:20px;align-items:center}}
.stat{{text-align:center}}
.stat .n{{font-size:22px;font-weight:700;color:var(--accent)}}
.stat .l{{font-size:10px;color:var(--muted);text-transform:uppercase;letter-spacing:.5px}}
.main{{padding:28px;max-width:1400px;margin:0 auto}}
.grid{{
  display:grid;
  grid-template-columns:repeat(auto-fill,minmax(320px,1fr));
  gap:20px;
  margin-top:24px;
}}
.card{{
  background:var(--surface);border:1px solid var(--border);border-radius:12px;
  padding:20px;cursor:pointer;transition:border-color .2s,transform .15s;
  text-decoration:none;color:inherit;display:block;
}}
.card:hover{{border-color:var(--accent);transform:translateY(-2px)}}
.card-top{{display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:12px;gap:8px}}
.card-badges{{display:flex;gap:6px;flex-wrap:wrap}}
.badge{{
  font-size:10px;font-weight:700;letter-spacing:.4px;text-transform:uppercase;
  padding:3px 8px;border-radius:20px;
}}
.badge-num{{
  background:rgba(108,99,255,.12);color:var(--accent);border:1px solid rgba(108,99,255,.25)
}}
.card-title{{
  font-size:15px;font-weight:700;line-height:1.35;color:var(--text);
  margin-bottom:8px;
  display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden
}}
.card-topic{{font-size:11px;color:var(--muted);margin-bottom:14px;
  white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.scores{{display:flex;gap:10px;margin-bottom:12px}}
.score-pill{{
  flex:1;background:var(--bg);border:1px solid var(--border);border-radius:6px;
  padding:7px 10px;text-align:center
}}
.score-pill .val{{font-size:18px;font-weight:700}}
.score-pill .lab{{font-size:9px;color:var(--muted);text-transform:uppercase;letter-spacing:.5px}}
.good{{color:var(--green)}}
.warn{{color:var(--yellow)}}
.bad{{color:var(--red)}}
.bar-wrap{{height:3px;background:var(--border);border-radius:2px;margin-top:4px}}
.bar{{height:3px;border-radius:2px}}
.bar-g{{background:var(--green)}}
.bar-w{{background:var(--yellow)}}
.bar-r{{background:var(--red)}}
.card-meta{{display:flex;justify-content:space-between;align-items:center;font-size:11px;color:var(--muted)}}
.card-meta .slug{{
  font-family:monospace;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:180px
}}
.preview-btn{{
  font-size:11px;font-weight:700;color:var(--accent);
  background:rgba(108,99,255,.1);border:1px solid rgba(108,99,255,.25);
  border-radius:5px;padding:3px 9px;text-decoration:none;
  transition:background .15s
}}
.preview-btn:hover{{background:rgba(108,99,255,.2)}}
.empty{{
  text-align:center;padding:80px 20px;color:var(--muted)
}}
.empty .icon{{font-size:48px;margin-bottom:16px}}
.filter-bar{{
  display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-bottom:4px
}}
.filter-btn{{
  font-size:12px;font-weight:600;padding:5px 14px;border-radius:20px;cursor:pointer;
  border:1px solid var(--border);background:var(--surface);color:var(--muted);
  transition:all .15s
}}
.filter-btn.active{{background:var(--accent);color:#fff;border-color:var(--accent)}}
.filter-btn:hover:not(.active){{border-color:var(--accent);color:var(--accent)}}
.section-title{{font-size:12px;font-weight:700;color:var(--muted);
  text-transform:uppercase;letter-spacing:.8px;margin-bottom:12px}}
</style>
</head>
<body>
<div class="topbar">
  <h1>Pipeline <span>Dashboard</span></h1>
  <div class="stats">
    <div class="stat"><div class="n" id="stat-total">0</div><div class="l">Articles</div></div>
    <div class="stat"><div class="n" id="stat-passed" style="color:var(--green)">0</div><div class="l">Ready</div></div>
    <div class="stat"><div class="n" id="stat-avg-q" style="color:var(--accent)">—</div><div class="l">Avg Quality</div></div>
  </div>
</div>

<div class="main">
  <div class="filter-bar">
    <span class="section-title">Filter:</span>
    <button class="filter-btn active" onclick="setFilter('all',this)">All</button>
    <button class="filter-btn" onclick="setFilter('ready',this)">Ready to Publish</button>
    <button class="filter-btn" onclick="setFilter('review',this)">Needs Review</button>
  </div>
  <div class="grid" id="grid"></div>
</div>

<script>
const articles = {articles_json};
let currentFilter = 'all';

function scoreClass(s){{ return s>=70?'good':s>=55?'warn':'bad'; }}
function barClass(s){{ return s>=70?'bar-g':s>=55?'bar-w':'bar-r'; }}
function passed(a){{ return a.quality_passed && a.seo_passed; }}

function render(){{
  const grid = document.getElementById('grid');
  let filtered = articles;
  if(currentFilter==='ready') filtered = articles.filter(a=>passed(a));
  if(currentFilter==='review') filtered = articles.filter(a=>!passed(a));

  document.getElementById('stat-total').textContent = articles.length;
  document.getElementById('stat-passed').textContent = articles.filter(a=>passed(a)).length;
  const avgQ = articles.length ? (articles.reduce((s,a)=>s+a.quality,0)/articles.length).toFixed(1) : '—';
  document.getElementById('stat-avg-q').textContent = avgQ;

  if(!filtered.length){{
    grid.innerHTML = '<div class="empty" style="grid-column:1/-1"><div class="icon">📭</div><p>No articles match this filter.</p></div>';
    return;
  }}

  grid.innerHTML = filtered.map((a,i) => {{
    const qc = scoreClass(a.quality), sc = scoreClass(a.seo);
    const qb = barClass(a.quality), sb = barClass(a.seo);
    const ok = passed(a);
    return `
    <a class="card" href="/article/${{a.article_id}}" target="_blank">
      <div class="card-top">
        <div class="card-badges">
          <span class="badge badge-num">#${{a.article_id}}</span>
          ${{ok?'<span class="badge" style="background:rgba(34,197,94,.12);color:#22c55e;border:1px solid rgba(34,197,94,.25)">Ready</span>':'<span class="badge" style="background:rgba(245,158,11,.12);color:#f59e0b;border:1px solid rgba(245,158,11,.25)">Review</span>'}}
        </div>
        <span class="preview-btn">Open ↗</span>
      </div>
      <div class="card-title">${{a.title}}</div>
      <div class="card-topic">🔍 ${{a.topic}}</div>
      <div class="scores">
        <div class="score-pill">
          <div class="val ${{qc}}">${{a.quality.toFixed(1)}}</div>
          <div class="bar-wrap"><div class="bar ${{qb}}" style="width:${{Math.min(100,a.quality)}}%"></div></div>
          <div class="lab">Quality</div>
        </div>
        <div class="score-pill">
          <div class="val ${{sc}}">${{a.seo.toFixed(1)}}</div>
          <div class="bar-wrap"><div class="bar ${{sb}}" style="width:${{Math.min(100,a.seo)}}%"></div></div>
          <div class="lab">SEO</div>
        </div>
        <div class="score-pill">
          <div class="val" style="color:var(--text)">${{a.word_count.toLocaleString()}}</div>
          <div class="bar-wrap"></div>
          <div class="lab">Words</div>
        </div>
      </div>
      <div class="card-meta">
        <span class="slug">/${{a.slug}}/</span>
        <span>${{a.word_count}} words</span>
      </div>
    </a>`;
  }}).join('');
}}

function setFilter(f, btn){{
  currentFilter = f;
  document.querySelectorAll('.filter-btn').forEach(b=>b.classList.remove('active'));
  btn.classList.add('active');
  render();
}}

render();
</script>
</body>
</html>"""

_ARTICLE_REDIRECT = """<!DOCTYPE html>
<html><head><meta charset="UTF-8">
<script>window.location.href = "/preview/{article_id}";</script>
</head><body>Redirecting…</body></html>"""


class _DashHandler(BaseHTTPRequestHandler):
    articles: list[dict] = []
    article_html_cache: dict[int, str] = {}

    def log_message(self, fmt, *args): pass

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/" or path == "/dashboard":
            self._send_html(
                _DASHBOARD_HTML.replace(
                    "{articles_json}",
                    __import__("json").dumps(self.__class__.articles)
                )
            )
        elif path.startswith("/article/"):
            try:
                art_id = int(path.split("/")[-1])
                html = self.__class__.article_html_cache.get(art_id, "")
                if html:
                    self._send_html(html)
                else:
                    self._send_text(404, f"Article {art_id} not in cache")
            except ValueError:
                self._send_text(404, "Not found")
        elif path.startswith("/preview/"):
            try:
                art_id = int(path.split("/")[-1])
                html = self.__class__.article_html_cache.get(art_id, "")
                if html:
                    self._send_html(html)
                else:
                    self._send_text(404, f"Article {art_id} not found")
            except ValueError:
                self._send_text(404, "Not found")
        elif path == "/action":
            self._send_text(200, '{"ok":true}')
        else:
            self._send_text(404, "Not found")

    def do_POST(self):
        if self.path == "/action":
            length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(length)
            resp = __import__("json").dumps({"ok": True, "url": ""}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(resp)))
            self.end_headers()
            self.wfile.write(resp)
        else:
            self._send_text(404, "Not found")

    def _send_html(self, html: str):
        enc = html.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(enc)))
        self.end_headers()
        self.wfile.write(enc)

    def _send_text(self, code: int, text: str):
        enc = text.encode()
        self.send_response(code)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(enc)))
        self.end_headers()
        self.wfile.write(enc)


def start_dashboard(
    articles: list[dict],
    article_html_cache: dict[int, str],
    port: int = 7777,
) -> None:
    _DashHandler.articles = articles
    _DashHandler.article_html_cache = article_html_cache

    server = HTTPServer(("localhost", port), _DashHandler)
    url = f"http://localhost:{port}/"
    webbrowser.open(url)
    logger.info("Dashboard started", url=url, articles=len(articles))
    print(f"\n  Dashboard: {url}")
    print(f"  Serving {len(articles)} articles — Ctrl+C to stop\n")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        logger.info("Dashboard stopped")
