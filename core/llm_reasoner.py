"""Local LLM reasoning via Ollama (https://ollama.com). Install Ollama
and pull a model first:

    ollama pull llama3.2

Used for two things:
1. Turning free-form speech/text into a structured intent when the fast
   keyword parser in intent_parser.py doesn't recognize the command.
2. Open-ended conversation when nothing else matches at all.

Everything here degrades gracefully -- if Ollama isn't reachable,
callers get None (or a friendly message) back instead of a crash, and
every built-in command and plugin keeps working via the rule-based
parser regardless.
"""
import json

try:
    import requests
except ImportError:
    requests = None

import config
from core.logging_utils import add_log

# Local & free by default; config.OLLAMA_HOST can point at any
# OpenAI-compatible base URL (self-hosted or a free endpoint).
OLLAMA_URL = (config.OLLAMA_HOST or "http://localhost:11434").rstrip("/") + "/api/chat"
DEFAULT_MODEL = config.OLLAMA_MODEL
TIMEOUT = 20


def _chat(messages, model=DEFAULT_MODEL, timeout=TIMEOUT):
    if requests is None:
        add_log("llm", "requests not installed; LLM calls unavailable.")
        return None
    try:
        resp = requests.post(
            OLLAMA_URL,
            json={"model": model, "messages": messages, "stream": False},
            timeout=timeout,
        )
        resp.raise_for_status()
        data = resp.json()
        return data.get("message", {}).get("content", "").strip()
    except requests.exceptions.ConnectionError:
        add_log("llm", "Ollama not reachable at localhost:11434. Is it running?")
        return None
    except Exception as e:
        add_log("llm", f"LLM call failed: {e}")
        return None


def classify_intent(text: str, available_intents: list, model=DEFAULT_MODEL):
    """Maps free text onto one of Jarvis's known intents. Returns a
    dict like {"intent": ..., "arg": ...}, or None if the LLM is
    unavailable or its reply can't be parsed as JSON."""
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
        model=model,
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


def chat_reply(text: str, model=DEFAULT_MODEL, history=None, source="ui"):
    """General conversational fallback when nothing else matches.

    `source` tailors reply length/style: voice replies get read aloud, so
    they stay short; typed replies (gui/web) can be fuller and more
    detailed since the user is reading, not listening.
    """
    if source == "voice":
        style = "Keep answers short (1-3 sentences) since they will be spoken aloud."
    else:
        style = (
            "This is a typed conversation, so give a full, helpful answer "
            "rather than a one-liner -- but stay natural and to the point, "
            "not padded."
        )

    messages = list(history or [])
    messages.append({
        "role": "system",
        "content": (
            "You are Jarvis, a helpful assistant running entirely locally on "
            f"the user's own Windows PC -- no cloud, no accounts. {style}"
        ),
    })
    messages.append({"role": "user", "content": text})
    reply = _chat(messages, model=model)
    return reply or "I couldn't reach the local language model. Is Ollama running?"


def answer_with_context(question: str, chunks, model=DEFAULT_MODEL, timeout=45):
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
        model=model,
        timeout=timeout,
    )
    return reply


def generate_plugin(description: str, template: str, model=DEFAULT_MODEL):
    """'Self-evolving' plugin drafting: asks the LLM to write a new
    plugin file implementing `description`, following `template`'s
    interface. The result is only ever written to plugins/pending/ for
    a human to read -- see plugin_loader.py. The instruction below is a
    soft nudge to the model, not a security boundary; the pending/
    review step is the actual safety mechanism."""
    system_prompt = (
        "You write a single self-contained Python file implementing a plugin "
        "for a local voice assistant. Follow this exact interface:\n\n"
        f"{template}\n\n"
        "Only use Python's standard library. Do not access the network, "
        "delete files, or run shell commands. Respond with the raw Python "
        "file contents only -- no markdown fences, no explanation."
    )

    reply = _chat(
        [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Write a plugin that: {description}"},
        ],
        model=model,
        timeout=60,
    )

    if reply:
        reply = reply.strip()
        if reply.startswith("```"):
            reply = reply.strip("`")
            if reply.lower().startswith("python"):
                reply = reply[6:]
    return reply
