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


def _fetch_scrapling(url: str):
    """Try Scrapling (stealth fetcher); return text or None."""
    try:
        from scrapling.fetchers import Fetcher
        page = Fetcher.get(url, timeout=30)
        try:
            text = page.get_all_text(ignore_tags=("script", "style"))
        except Exception:
            text = _strip_tags(getattr(page, "body", "") or "")
        return (text or "").strip()
    except Exception as e:
        add_log("web", f"Scrapling fetch failed, falling back: {e}")
        return None


def _fetch_requests(url: str):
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


def fetch(url: str):
    """Return clean text of a page, or None if it can't be fetched."""
    if not url or not str(url).lower().startswith(("http://", "https://")):
        add_log("web", f"refusing non-http url: {url}")
        return None
    if requests is None:
        add_log("web", "requests not installed; web fetch unavailable.")
        return None
    text = _fetch_scrapling(str(url))
    if not text:
        text = _fetch_requests(str(url))
    return (text or "").strip() or None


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
