"""Gateway to the vendored Agent-Reach (github.com/Panniantong/Agent-Reach,
MIT). Agent-Reach is a scaffolding + diagnostics layer that configures and
health-checks upstream tools (gh CLI, yt-dlp, xreach, Jina Reader, ...) so
an agent can read/search 13+ platforms with zero API keys.

This module bridges it into Jarvis's own web layer:

  doctor()  -> Agent-Reach's own availability report (which channels work)
  read(url) -> Agent-Reach's "web" channel mechanism (Jina Reader, returns
               Markdown) first, then Jarvis's Scrapling/requests fetch
  search(q) -> Jarvis's DuckDuckGo search

The Jina Reader mechanism is implemented natively in core.web._fetch_jina
(sourced from Agent-Reach's channels/web.py) so the hot path needs no
PyYAML; doctor() imports the real package when its deps are present.
"""
from core.logging_utils import add_log


def doctor() -> str:
    """Run Agent-Reach's own diagnostics; degrades to a stub when the
    package/deps are unavailable."""
    try:
        from core.vendor import ensure_agent_reach
        ensure_agent_reach()
        from agent_reach.core import AgentReach
        return AgentReach().doctor_report()
    except Exception as e:
        add_log("web", f"Agent-Reach doctor unavailable: {e}")
        return ("Agent-Reach diagnostics unavailable (needs PyYAML + upstream "
                "tools). Using the built-in web layer.")


def read(url: str):
    """Read a URL as Markdown via the Agent-Reach web-channel mechanism
    (Jina Reader), then fall back to Jarvis's own fetch ladder."""
    from core import web
    text = web._fetch_jina(str(url))
    if text:
        return text
    return web.fetch(str(url))


def search(query: str, limit: int = 5):
    """Search the web (DuckDuckGo, free; Agent-Reach configures search
    tools but delegates the call to upstream CLIs)."""
    from core import web
    return web.search(query, limit=limit)
