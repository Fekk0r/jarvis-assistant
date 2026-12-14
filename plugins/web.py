"""Web perception -- Jarvis's "agent reach" for reading the internet.

Read-only by design: it searches the web and fetches page text so the
assistant can answer from live information. It never downloads or runs
code here -- skill acquisition goes through SkillManager's pipeline
(via the "fetch skill" intent) instead.

Examples:
    "look up the weather in Brescia"
    "search the web for Qwen3 6GB VRAM"
    "fetch https://en.wikipedia.org/wiki/Mistral_(company)"
    "what does the web say about the new Qwen model"

Declares network only. Fetching uses Scrapling's stealth fetcher when it
is installed, and falls back to plain requests otherwise.
"""
import re

import config

PERMISSIONS = ["network"]
PLUGIN_NAME = "web"
TRIGGERS = [
    "look up", "lookup", "search the web", "search web", "web search",
    "what does the web say", "what does the internet say", "fetch ",
    "browse ", "read this page", "google ",
]

MAX_RESULTS = 5
SNIPPET_CHARS = 1500


def parse_request(text: str):
    """Split a web command into ('search', query) or ('fetch', url)."""
    t = text.strip()

    fetch = re.match(r"(?:fetch|browse|read this page|open page)\s+(https?://\S+)", t, re.IGNORECASE)
    if fetch:
        return "fetch", fetch.group(1).strip(".,)!")

    m = re.match(
        r"^(?:look up|lookup|search the web|search web|web search|google)\s+(?:for\s+)?(.+)",
        t, re.IGNORECASE)
    if m:
        return "search", m.group(1).strip()

    m = re.match(r"^what does the (?:web|internet) say(?: about)?\s+(.+)", t, re.IGNORECASE)
    if m:
        return "search", m.group(1).strip()

    return None, None


def handle(text, context):
    from core import web

    kind, target = parse_request(text)
    if kind == "fetch":
        content = web.fetch(target)
        if not content:
            return {"success": False,
                    "message": f"I couldn't read {target}. It may be down or paywalled."}
        snippet = " ".join(content.split())[:SNIPPET_CHARS]
        return {"success": True,
                "message": f"From {target}: {snippet}"}

    if kind == "search":
        results = web.search(target, limit=MAX_RESULTS)
        if not results:
            return {"success": False, "message": f"I couldn't reach the web to search for '{target}'."}
        lines = [f"{r['title']} -- {r['url']}" for r in results]
        return {"success": True,
                "message": f"Found {len(results)} result(s) for '{target}': " + " | ".join(lines)}

    return {"success": False,
            "message": "Say 'look up <thing>' or 'fetch <url>'."}
