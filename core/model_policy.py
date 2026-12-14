"""Policy for the model layer: local/self-hosted providers only.

The router selects names; this module validates that the endpoint and model
configuration stay inside the no-paid-API boundary.
"""
from __future__ import annotations

from urllib.parse import urlparse

_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
_BLOCKED_PROVIDER_WORDS = {
    "openai", "anthropic", "google", "vertex", "gemini", "azure", "bedrock",
    "cohere", "mistral.ai", "groq", "together", "replicate", "perplexity",
}
_ROLES = {"chat", "intent", "code", "embed", "vision"}


def is_local_endpoint(endpoint: str) -> bool:
    parsed = urlparse(str(endpoint))
    return parsed.scheme in {"http", "https"} and parsed.hostname in _LOCAL_HOSTS


def provider_is_blocked(provider: str) -> bool:
    value = str(provider or "").lower()
    return any(word in value for word in _BLOCKED_PROVIDER_WORDS)


def validate_endpoint(endpoint: str, local_only: bool = True) -> str:
    endpoint = str(endpoint or "").rstrip("/")
    if not endpoint:
        raise ValueError("model endpoint is empty")
    if local_only and not is_local_endpoint(endpoint):
        raise ValueError("model endpoint must be a local HTTP service")
    return endpoint


def validate_role(role: str) -> str:
    role = str(role).lower().strip()
    if role not in _ROLES:
        raise ValueError(f"unknown model role: {role}")
    return role


def select(role: str, model: str, endpoint: str = "http://localhost:11434", local_only: bool = True) -> dict[str, str]:
    role = validate_role(role)
    endpoint = validate_endpoint(endpoint, local_only=local_only)
    if not str(model).strip():
        raise ValueError("model name is empty")
    if provider_is_blocked(model) or provider_is_blocked(endpoint):
        raise ValueError("paid/hosted model provider is blocked by local-only policy")
    return {"role": role, "model": str(model).strip(), "endpoint": endpoint}


def safe_options(options: dict | None) -> dict:
    """Keep only bounded generation knobs before passing them to a model."""
    options = options if isinstance(options, dict) else {}
    result = {}
    for key in ("num_ctx", "temperature", "top_p", "top_k", "repeat_penalty"):
        if key not in options:
            continue
        try:
            value = float(options[key])
            if key in {"num_ctx", "top_k"}:
                value = int(value)
            if value >= 0:
                result[key] = value
        except (TypeError, ValueError):
            continue
    result["num_ctx"] = min(int(result.get("num_ctx", 4096)), 32768)
    return result
