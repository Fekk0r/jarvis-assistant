"""Agent reach -- the assistant fills its own knowledge gaps by searching
and reading the web, autonomously, with no prompt.

This is the difference between "web access is *available*" and "the agent
*reaches*": `answer()` is wired into the open-chat fallback in
core/assistant.py, so when a question isn't a built-in command the agent
searches, fetches, and answers from live sources on its own.

Everything degrades: no network -> [] -> callers fall back to the plain
local LLM. Read-only -- any *code* discovered here flows through the
skill pipeline, never executes from a search result.
"""
import config
from core import web
from core.logging_utils import add_log

_SNIPPET_CHARS = 4000


def research(question: str, max_results=None, max_pages=None):
    """Search the web and fetch the top pages, returning context as a
    list of (text, url). Returns [] when offline / no results / fetch
    failures -- callers treat that as "nothing to work with"."""
    if not question or not question.strip():
        return []
    try:
        results = web.search(
            question, limit=max_results or config.AGENT_REACH_MAX_RESULTS)
    except Exception as e:
        add_log("web", f"agent-reach search failed: {e}")
        return []

    pages = []
    max_pages = max_pages or config.AGENT_REACH_MAX_PAGES
    for r in results:
        if len(pages) >= max_pages:
            break
        url = r.get("url")
        if not url:
            continue
        try:
            text = web.fetch(url)
        except Exception as e:
            add_log("web", f"agent-reach fetch failed: {e}")
            continue
        if text:
            pages.append((" ".join(text.split())[:_SNIPPET_CHARS], url))
    return pages


def answer(question: str):
    """Grounded answer over live web sources. Returns a dict
    {'success': True, 'message': ..., 'sources': [...]} when the web + LLM
    both cooperate, else None (caller falls back to plain chat)."""
    import core.llm_reasoner as llm_reasoner

    sources = research(question)
    if not sources:
        return None
    try:
        reply = llm_reasoner.answer_with_sources(question, sources)
    except Exception as e:
        add_log("llm", f"agent-reach answer failed: {e}")
        return None
    if not reply:
        return None
    return {
        "success": True,
        "message": reply,
        "sources": [url for _text, url in sources],
    }
