"""Model router: pick the right model per task.

Different jobs have wildly different size/speed needs, so the assistant
never uses one model for everything:

  chat    -- open conversation + RAG answers (the "brain")
  intent  -- command classification (should be tiny & fast)
  code    -- the self-coding loop (writing new skills)
  embed   -- semantic-memory embeddings (small, specialized)
  vision  -- screen OCR fallback (small multimodal)

Every consumer in llm_reasoner / embeddings / screen resolves its model
through here, so swapping a model is a one-line change in config.py --
no code edits. Any role left unset falls back to OLLAMA_MODEL.

This module is pure config plumbing (no network, no heavy imports) so it
is unit-testable in CI.
"""
import config

_ROLE_KEYS = {
    "chat": "CHAT_MODEL",
    "intent": "INTENT_MODEL",
    "code": "CODE_MODEL",
    "embed": "EMBED_MODEL",
    "vision": "VISION_MODEL",
}

_DEFAULTS = {
    "chat": {"num_ctx": 4096, "temperature": 0.7},
    "intent": {"num_ctx": 2048, "temperature": 0.0},
    "code": {"num_ctx": 4096, "temperature": 0.3},
    "vision": {"num_ctx": 4096, "temperature": 0.0},
}


def model_for(role: str) -> str:
    """Resolve and validate the local model name for a role."""
    key = _ROLE_KEYS.get(role)
    value = getattr(config, key, None) if key else None
    value = value or getattr(config, "OLLAMA_MODEL", "llama3.2")
    # Keep the existing pure lookup API while enforcing the local-only policy
    # at the boundary where a model is actually selected.
    from core.model_policy import select
    select(role if role in _ROLE_KEYS else "chat", value, base_url(), local_only=getattr(config, "AGENT_LOCAL_ONLY", True))
    return value


def options_for(role: str) -> dict:
    """Generation options for a role: global MODEL_OPTIONS overridden by
    per-role defaults and config.INTENT_OPTIONS."""
    opts = {}
    base = getattr(config, "MODEL_OPTIONS", None)
    if isinstance(base, dict):
        opts.update(base)
    opts.update(_DEFAULTS.get(role, {}))
    if role == "intent":
        extra = getattr(config, "INTENT_OPTIONS", None)
        if isinstance(extra, dict):
            opts.update(extra)
    return opts


def keep_alive() -> str:
    return getattr(config, "OLLAMA_KEEP_ALIVE", "30m")


def base_url() -> str:
    from core.model_policy import validate_endpoint
    endpoint = (getattr(config, "OLLAMA_HOST", None) or "http://localhost:11434").rstrip("/")
    return validate_endpoint(endpoint, local_only=getattr(config, "AGENT_LOCAL_ONLY", True))
