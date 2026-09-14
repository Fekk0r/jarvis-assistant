"""Web access for the agent ("agent reach").

Two read-only capabilities, both fully free (no API keys):

  search(query) -- DuckDuckGo's HTML endpoint, parsed into
                   [{'title', 'url', 'snippet'}, ...]
  fetch(url)    -- pull a page and return clean text, using Scrapling
                   when installed (stealth/JS handling), else requests +
                   a simple HTML-to-text fallback.

Everything degrades gracefully: missing packages or network errors return
[] / None instead of raising, so the assistant can say "I couldn't reach
the web" rather than crash. Downloaded *code* never executes here -- that
belongs to SkillManager, which requires provenance and runs the full
scan -> trial -> install -> rollback pipeline.
"""
import html
import re
from urllib.parse import unquote

from core.logging_utils import add_log

try:
    import requests
except ImportError:
    requests = None


# ------------------------------------------------------------------ search
def parse_search_html(page: str, limit: int = 5):
    """Extract (title, url, snippet) results from DuckDuckGo HTML. Pure
    function, unit-testable without network."""
    results = []
    # Each result is an <a class="result__a" href="...">Title</a> followed
    # later by an <a class="result__snippet">Snippet</a>.
    anchors = re.findall(
        r'<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>',
        page, re.IGNORECASE | re.DOTALL,
    )
    snippets = re.findall(
        r'<a[^>]+class="result__snippet"[^>]*>(.*?)</a>',
        page, re.IGNORECASE | re.DOTALL,
    )

    def clean(raw):
        text = re.sub(r"<[^>]+>", "", raw or "")
        return html.unescape(text).strip()

    for i, (href, title) in enumerate(anchors):
        if i >= limit:
            break
        # DuckDuckGo wraps results in a redirect; unwrap + URL-decode the
        # real target (uddg is percent-encoded).
        m = re.search(r"[?&]uddg=([^&]+)", href)
        url = unquote(m.group(1)) if m else html.unescape(href)
        snippet = clean(snippets[i]) if i < len(snippets) else ""
        results.append({"title": clean(title), "url": url, "snippet": snippet})
    return results


def search(query: str, limit: int = 5):
    """Search the web (DuckDuckGo HTML, free). Returns a list of result
    dicts, or [] when unreachable."""
    if requests is None:
        add_log("web", "requests not installed; web search unavailable.")
        return []
    import config
    try:
        resp = requests.get(
            config.WEB_SEARCH_URL,
            params={"q": query},
            headers={"User-Agent": "Mozilla/5.0 (Jarvis local assistant)"},
            timeout=config.WEB_FETCH_TIMEOUT,
        )
        resp.raise_for_status()
        return parse_search_html(resp.text, limit=limit)
    except Exception as e:
        add_log("web", f"search failed: {e}")
        return []


# -------------------------------------------------------------------- fetch
def _strip_tags(raw: str) -> str:
    raw = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", raw)
    raw = re.sub(r"(?s)<[^>]+>", " ", raw)
    raw = html.unescape(raw)
    return re.sub(r"[ \t\r\f\v]+", " ", raw).strip()


def _adaptor_text(page) -> str:
    """Extract clean text from a Scrapling response/adaptor object,
    tolerating API differences across versions."""
    try:
        text = page.get_all_text(ignore_tags=("script", "style"))
        if text:
            return (text or "").strip()
    except Exception:
        pass
    try:
        return _strip_tags(getattr(page, "body", "") or "")
    except Exception:
        return ""


def _fetch_scrapling(url: str):
    """Try Scrapling's stealth TLS fetcher; return text or None."""
    try:
        from core.vendor import ensure_scrapling
        ensure_scrapling()  # vendored copy from GitHub, fallback to pip
        from scrapling.fetchers import Fetcher
        page = Fetcher.get(url, timeout=30)
        return _adaptor_text(page) or None
    except Exception as e:
        add_log("web", f"Scrapling fetch failed: {e}")
        return None


def _fetch_stealthy(url: str):
    """Camoufox-based stealth fetch (scrapling[fetchers]); anti-bot."""
    try:
        from core.vendor import ensure_scrapling
        ensure_scrapling()
        from scrapling.fetchers import StealthyFetcher
        page = StealthyFetcher.fetch(url, timeout=30, headless=True)
        return _adaptor_text(page) or None
    except Exception as e:
        add_log("web", f"StealthyFetcher (Camoufox) fetch failed: {e}")
        return None


def _fetch_dynamic(url: str):
    """Playwright-based fetch for JS-rendered pages (scrapling[fetchers])."""
    try:
        from core.vendor import ensure_scrapling
        ensure_scrapling()
        from scrapling.fetchers import DynamicFetcher
        page = DynamicFetcher.fetch(url, timeout=30, headless=True)
        return _adaptor_text(page) or None
    except Exception as e:
        add_log("web", f"DynamicFetcher (Playwright) fetch failed: {e}")
        return None


def _fetch_requests(url: str):
    if requests is None:
        add_log("web", "requests not installed; basic fetch unavailable.")
        return None
    try:
        resp = requests.get(
            url,
            headers={"User-Agent": "Mozilla/5.0 (Jarvis local assistant)"},
            timeout=30,
        )
        resp.raise_for_status()
        # Try to respect the declared charset, else assume UTF-8.
        encoding = resp.encoding or "utf-8"
        return _strip_tags(resp.content.decode(encoding, errors="replace"))
    except Exception as e:
        add_log("web", f"requests fetch failed: {e}")
        return None


def _fetch_jina(url: str):
    """Read a URL as Markdown via Jina Reader (https://r.jina.ai/<url>),
    the same mechanism Panniantong/Agent-Reach's 'web' channel uses. Free,
    no keys, stdlib-only."""
    import config
    if not getattr(config, "WEB_JINA_ENABLED", True):
        return None
    try:
        import urllib.request
        req = urllib.request.Request(
            f"https://r.jina.ai/{url}",
            headers={"User-Agent": "Mozilla/5.0 (Jarvis local assistant)",
                     "Accept": "text/plain"},
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = resp.read(5 * 1024 * 1024)
        return body.decode("utf-8", errors="replace").strip() or None
    except Exception as e:
        add_log("web", f"Jina Reader fetch failed: {e}")
        return None


def _fetch_firecrawl(url: str):
    """Scrape a URL through a self-hosted Firecrawl server using the
    vendored firecrawl-py SDK. Returns Markdown, or None when disabled/
    unreachable."""
    import config
    if not getattr(config, "FIRECRAWL_ENABLED", False):
        return None
    try:
        from core.vendor import ensure_firecrawl_sdk
        ensure_firecrawl_sdk()
        from firecrawl import FirecrawlApp
        app = FirecrawlApp(
            api_key=getattr(config, "FIRECRAWL_API_KEY", "fc-local"),
            api_url=getattr(config, "FIRECRAWL_API_URL", "http://localhost:3002"),
        )
        result = app.scrape_url(url, params={"formats": ["markdown"]})
        md = result.get("markdown") if isinstance(result, dict) else None
        return md.strip() if md else None
    except Exception as e:
        add_log("web", f"Firecrawl scrape failed: {e}")
        return None


def fetch(url: str):
    """Return clean text of a page, or None if it can't be fetched.

    The fetcher used is config.WEB_FETCHER; "auto" walks the ladder from
    strongest to weakest and stops at the first success, so a machine
    without Camoufox/Playwright still gets a basic fetch."""
    if not url or not str(url).lower().startswith(("http://", "https://")):
        add_log("web", f"refusing non-http url: {url}")
        return None
    import config
    ladder = {
        "basic": [_fetch_scrapling, _fetch_requests],
        "stealth": [_fetch_stealthy, _fetch_scrapling, _fetch_requests],
        "dynamic": [_fetch_dynamic, _fetch_scrapling, _fetch_requests],
        "auto": [_fetch_stealthy, _fetch_dynamic, _fetch_scrapling,
                 _fetch_jina, _fetch_requests],
    }
    for fetcher in ladder.get(getattr(config, "WEB_FETCHER", "auto"), ladder["auto"]):
        text = fetcher(str(url))
        if text:
            return text
    return None


def crawl(url: str):
    """Return clean Markdown of a page/site. Tries Crawl4AI (self-hosted),
    then Firecrawl (if enabled), then falls back to fetch()."""
    try:
        import asyncio
        from crawl4ai import AsyncWebCrawler

        async def _go():
            async with AsyncWebCrawler() as crawler:
                result = await crawler.arun(url=str(url))
                md = getattr(result, "markdown", None)
                if md:
                    return md
                return getattr(result, "text", "") or ""

        text = asyncio.run(_go())
        if text and text.strip():
            return text.strip()
    except Exception as e:
        add_log("web", f"Crawl4AI crawl failed: {e}")

    firecrawl = _fetch_firecrawl(str(url))
    if firecrawl:
        return firecrawl
    return fetch(url)


def rewrite_code_url(url: str) -> str:
    """Normalize a page URL into a raw code URL where possible. Handles
    GitHub blob URLs (-> raw.githubusercontent.com) and gists."""
    u = str(url).strip()
    if "github.com" in u and "/blob/" in u:
        u = u.replace("github.com", "raw.githubusercontent.com").replace("/blob/", "/")
    elif "gist.github.com" in u and "/raw" not in u:
        u = u.rstrip("/") + "/raw"
    return u


def fetch_code(url: str):
    """Fetch raw code from a URL (for skill acquisition). Handles GitHub
    blob URLs by converting them to raw URLs. Returns text or None."""
    u = rewrite_code_url(url)
    if requests is None:
        return None
    try:
        resp = requests.get(u, timeout=30)
        resp.raise_for_status()
        return resp.text
    except Exception as e:
        add_log("web", f"fetch_code failed: {e}")
        return None
