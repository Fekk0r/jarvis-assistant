"""Browser agent -- operate a real browser to complete multi-step web
tasks, via browser-use (https://github.com/browser-use/browser-use).

Say or type:
    "use the browser to find the cheapest RTX 4070 under 600 euro"
    "browse to <url> and tell me what the headline is"

The browser is driven by the LOCAL LLM (config.CHAT_MODEL via Ollama's
OpenAI-compatible endpoint), so it stays free and private. Install once:

    pip install browser-use
    playwright install chromium

Declares network+shell: it launches a real Chromium subprocess and
browses the web, so it is face-gated at runtime like other powerful
skills. If browser-use isn't installed, it answers with setup steps
instead of crashing.
"""
import re
import threading

import config

PERMISSIONS = ["network", "shell"]
PLUGIN_NAME = "browser_agent"
TRIGGERS = ["use the browser", "drive the browser", "have the browser", "browse to"]

_LEAD_VERBS = (
    "use the browser to", "drive the browser to", "have the browser to",
    "use the browser", "drive the browser", "have the browser", "browse to",
)
_TIMEOUT = 600  # seconds -- real browser tasks take a while


def parse_task(text: str) -> str:
    """Strip the leading verb phrase, leaving the actual task."""
    t = text.strip()
    low = t.lower()
    for verb in _LEAD_VERBS:
        if low.startswith(verb):
            return t[len(verb):].strip(" ,:.")
    return t


def _make_llm(cfg):
    """Build a browser-use-compatible LLM pointed at the local Ollama.
    Returns None if the required packages are missing. Tolerates both the
    browser_use.ChatOpenAI and langchain_openai.ChatOpenAI APIs."""
    base_url = (getattr(cfg, "OLLAMA_HOST", "http://localhost:11434")).rstrip("/") + "/v1"
    model = getattr(cfg, "CHAT_MODEL", None) or "llama3.2"
    attempts = []
    try:
        from browser_use import ChatOpenAI as BUOpenAI
        attempts.append(("browser_use.ChatOpenAI", BUOpenAI))
    except Exception:
        pass
    try:
        from langchain_openai import ChatOpenAI as LCOpenAI
        attempts.append(("langchain_openai.ChatOpenAI", LCOpenAI))
    except Exception:
        pass

    for name, cls in attempts:
        for kwargs in (
            {"model": model, "base_url": base_url, "api_key": "ollama"},
            {"model": model, "openai_api_base": base_url, "openai_api_key": "ollama"},
        ):
            try:
                return cls(**kwargs)
            except TypeError:
                continue
            except Exception:
                continue
    return None


def _extract_result(result, agent):
    """Pull a readable answer out of a browser-use result object across
    API versions."""
    if result is None:
        return "The browser agent finished, but returned nothing."
    final = getattr(result, "final_result", None)
    if callable(final):
        try:
            text = final()
        except Exception:
            text = None
        if text:
            return str(text).strip()
    if isinstance(result, str):
        return result.strip()
    try:
        state = agent.state()
        if isinstance(state, dict) and state.get("answer"):
            return str(state["answer"]).strip()
    except Exception:
        pass
    try:
        history = result.history()
        if history:
            return str(history[-1] if isinstance(history, list) else history).strip()[:2000]
    except Exception:
        pass
    return str(result).strip()[:2000]


def _run_async(coro):
    """Run a coroutine to completion in a fresh thread so it also works
    from async callers (dashboard) where asyncio.run would fail."""
    box = {}
    def runner():
        import asyncio
        box["value"] = asyncio.run(coro)
    thread = threading.Thread(target=runner, daemon=True)
    thread.start()
    thread.join(timeout=_TIMEOUT)
    if thread.is_alive():
        raise TimeoutError("browser agent timed out")
    if "value" in box:
        return box["value"]
    raise RuntimeError("browser agent thread failed")


def _run_browser_use(task: str, cfg):
    """Run one browser task. Returns the answer text, or None when
    browser-use isn't installed (so the caller can print setup steps)."""
    try:
        from browser_use import Agent
    except ImportError:
        return None
    llm = _make_llm(cfg)
    if llm is None:
        return None
    agent = Agent(task=task, llm=llm)
    result = _run_async(agent.run())
    return _extract_result(result, agent)


def handle(text, context):
    task = parse_task(text)
    if not task:
        return {"success": False, "message": "What should I do in the browser?"}
    try:
        answer = _run_browser_use(task, config)
    except TimeoutError as e:
        return {"success": False, "message": str(e)}
    except Exception as e:
        return {"success": False, "message": f"Browser agent failed: {e}"}
    if answer is None:
        return {
            "success": False,
            "message": (
                "browser-use isn't installed. To enable the browser agent, run: "
                "pip install browser-use, then: playwright install chromium."
            ),
        }
    return {"success": True, "message": answer}
