"""Local LLM reasoning via Ollama (https://ollama.com). Install Ollama
and pull a model first:

    ollama pull llama3.2

Used for four jobs, each routed to its own model (see core/model_router.py
and ENGINE.md):

1. classify_intent    -- free-form speech -> structured intent (tiny model)
2. chat_reply         -- open-ended conversation
3. answer_with_context-- grounded answers over the user's files (RAG)
4. generate_plugin    -- the self-coding loop (writing new skills)

Everything degrades gracefully -- if Ollama isn't reachable, callers get
None (or a friendly message) instead of a crash, and every built-in
command keeps working via the rule-based parser regardless.
"""
import json

try:
    import requests
except ImportError:
    requests = None

from core.logging_utils import add_log
from core.model_router import base_url, keep_alive, model_for, options_for

TIMEOUT = 20


def _chat(messages, model=None, timeout=TIMEOUT, options=None):
    if requests is None:
        add_log("llm", "requests not installed; LLM calls unavailable.")
        return None
    model = model or model_for("chat")
    payload = {
        "model": model,
        "messages": messages,
        "stream": False,
        "keep_alive": keep_alive(),
    }
    if options:
        payload["options"] = options
    try:
        resp = requests.post(
            base_url() + "/api/chat",
            json=payload,
            timeout=timeout,
        )
        resp.raise_for_status()
        data = resp.json()
        return data.get("message", {}).get("content", "").strip()
    except requests.exceptions.ConnectionError:
        add_log("llm", f"Ollama not reachable at {base_url()}. Is it running?")
        return None
    except Exception as e:
        add_log("llm", f"LLM call failed: {e}")
        return None


def classify_intent(text: str, available_intents: list, model=None):
    """Maps free text onto one of Jarvis's known intents. Returns a
    dict like {"intent": ..., "arg": ...}, or None if the LLM is
    unavailable or its reply can't be parsed as JSON.

    Uses the small, fast 'intent' model by default."""
    intent_list = ", ".join(available_intents)
    system_prompt = (
        "You convert a spoken command into ONE JSON object and nothing else. "
        f'Valid "intent" values are: {intent_list}, or "chat" if none fit. '
        'If the command references a filename, app name, window, search query, '
        'or website, put it in "arg". '
        'Respond with strict JSON only, e.g. {"intent": "open_app", "arg": "notepad"}. '
        "No markdown, no explanation, no code fences."
    )

    reply = _chat(
        [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": text},
        ],
        model=model or model_for("intent"),
        timeout=15,
        options=options_for("intent"),
    )
    if not reply:
        return None

    cleaned = reply.strip().strip("`")
    if cleaned.lower().startswith("json"):
        cleaned = cleaned[4:].strip()

    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict) and "intent" in parsed:
            return parsed
    except json.JSONDecodeError:
        add_log("llm", f"Could not parse LLM intent JSON: {reply[:200]}")

    return None


def chat_reply(text: str, model=None, history=None, source="ui", context=None):
    """General conversational fallback when nothing else matches.

    `source` tailors reply length/style: voice replies get read aloud, so
    they stay short; typed replies (gui/web) can be fuller and more
    detailed since the user is reading, not listening.

    `context` is an optional block (e.g. recalled memories or web sources)
    injected so the reply is grounded in what the agent already knows."""
    if source == "voice":
        style = "Keep answers short (1-3 sentences) since they will be spoken aloud."
    else:
        style = (
            "This is a typed conversation, so give a full, helpful answer "
            "rather than a one-liner -- but stay natural and to the point, "
            "not padded."
        )

    messages = list(history or [])
    system = (
        "You are Jarvis, a helpful assistant running entirely locally on "
        f"the user's own Windows PC -- no cloud, no accounts. {style}"
    )
    if context:
        system += (
            f"\n\nRelevant memory / context (use it if it helps, ignore if not):\n{context}"
        )
    messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": text})
    reply = _chat(messages, model=model or model_for("chat"),
                  options=options_for("chat"))
    return reply or "I couldn't reach the local language model. Is Ollama running?"


def answer_with_context(question: str, chunks, model=None, timeout=45):
    """Grounded answer over retrieved document chunks. `chunks` is a list
    of (text, path). Returns None if the LLM is unreachable."""
    if not chunks:
        return None
    context = "\n\n".join(
        f"[{i + 1}] (file: {path})\n{text}" for i, (text, path) in enumerate(chunks)
    )
    system_prompt = (
        "You are Jarvis, answering questions about the user's own local files. "
        "Use ONLY the provided excerpts. Cite the file in parentheses where "
        "relevant. If the excerpts don't answer the question, say so plainly "
        "instead of guessing."
    )
    reply = _chat(
        [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Excerpts:\n{context}\n\nQuestion: {question}"},
        ],
        model=model or model_for("chat"),
        timeout=timeout,
        options=options_for("chat"),
    )
    return reply


def generate_plugin(description: str, template: str, model=None):
    """'Self-evolving' plugin drafting: asks the LLM to write a new
    plugin file implementing `description`, following `template`'s
    interface. Uses the 'code' model. The result is only ever written to
    plugins/pending/ (or run through the skill-manager pipeline), so the
    review/trial step is the actual safety mechanism."""
    system_prompt = (
        "You write a single self-contained Python file implementing a plugin "
        "for a local voice assistant. Follow this exact interface:\n\n"
        f"{template}\n\n"
        "Only use Python's standard library. Do not access the network, "
        "delete files, or run shell commands. Respond with the raw Python "
        "file contents only -- no markdown fences, no explanation."
    )
    from core.ponytail import minimalism_instruction
    system_prompt = minimalism_instruction() + system_prompt

    reply = _chat(
        [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Write a plugin that: {description}"},
        ],
        model=model or model_for("code"),
        timeout=60,
        options=options_for("code"),
    )

    if reply:
        reply = reply.strip()
        if reply.startswith("```"):
            reply = reply.strip("`")
            if reply.lower().startswith("python"):
                reply = reply[6:]
    return reply


def answer_with_sources(question: str, sources, model=None, timeout=45):
    """Grounded answer over live web sources. `sources` is a list of
    (text, url). Returns None if the LLM is unreachable."""
    if not sources:
        return None
    context = "\n\n".join(
        f"[{i + 1}] ({url})\n{text}" for i, (text, url) in enumerate(sources)
    )
    system_prompt = (
        "You are Jarvis, answering a question using web sources just "
        "fetched. Use ONLY the provided excerpts. Cite the source URL(s) "
        "in parentheses where relevant. If the excerpts don't answer the "
        "question, say so plainly instead of guessing."
    )
    reply = _chat(
        [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Sources:\n{context}\n\nQuestion: {question}"},
        ],
        model=model or model_for("chat"),
        timeout=timeout,
        options=options_for("chat"),
    )
    return reply


def review_plugin(code: str, description: str, model=None):
    """ECC-inspired fresh-context self-review: a second, independent LLM
    pass judges the generated/downloaded skill before it runs. Returns a
    dict like {'ok': bool, 'issues': str}, or None if the LLM is
    unreachable (callers treat None as "no review available, proceed").

    The reviewer is deliberately NOT shown the generation history -- a
    fresh context catches mistakes the author's own context would
    rationalize away. This is the "verify your own work" step of the
    engineering loop.
    """
    system_prompt = (
        "You are a strict, independent code reviewer. You are shown a Python "
        "plugin for a local voice assistant. The plugin MUST define "
        "PLUGIN_NAME, TRIGGERS, and a handle(text, context) -> dict function, "
        "must import cleanly, and must NOT do anything destructive (no "
        "deleting files, no network calls unless clearly required, no "
        "subprocess use). Judge correctness and safety ONLY.\n"
        "Also reject needless bloat: unnecessary abstractions, dead code, or "
        "boilerplate that a shorter solution would avoid.\n"
        'Respond with strict JSON only: {"ok": true, "issues": ""} or '
        '{"ok": false, "issues": "why not"}. No markdown, no code fences.'
    )
    reply = _chat(
        [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Request: {description}\n\nCode:\n{code}"},
        ],
        model=model or model_for("code"),
        timeout=45,
        options={"num_ctx": 4096, "temperature": 0.0},
    )
    if not reply:
        return None
    cleaned = reply.strip().strip("`")
    if cleaned.lower().startswith("json"):
        cleaned = cleaned[4:].strip()
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict) and "ok" in parsed:
            return {"ok": bool(parsed["ok"]), "issues": str(parsed.get("issues", ""))}
    except json.JSONDecodeError:
        add_log("llm", f"Could not parse skill review JSON: {reply[:200]}")
    return None
