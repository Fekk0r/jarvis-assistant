"""Free/local input, output and capability guardrails."""
from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlparse

_SECRET_PATTERNS = (
    re.compile(r"(?i)(api[_ -]?key|access[_ -]?token|secret|password)\s*[:=]\s*[^\s,;]+"),
    re.compile(r"\b(?:sk|key|token)_[A-Za-z0-9_-]{12,}\b"),
)
_PAID_PROVIDER_NAMES = {"openai", "anthropic", "google", "azure", "bedrock", "vertex", "elevenlabs", "suno", "heygen", "runway"}


@dataclass(frozen=True)
class GuardrailResult:
    allowed: bool
    reason: str = ""


def validate_input(text: str, max_chars: int = 20_000) -> GuardrailResult:
    if not isinstance(text, str) or not text.strip():
        return GuardrailResult(False, "empty input")
    if len(text) > max_chars:
        return GuardrailResult(False, "input exceeds local context limit")
    return GuardrailResult(True)


def scrub_secrets(text: str) -> str:
    result = str(text)
    for pattern in _SECRET_PATTERNS:
        result = pattern.sub(lambda match: match.group(0).split("=")[0].split(":")[0] + "=[REDACTED]", result)
    return result


def validate_output(text: str, max_chars: int = 50_000) -> GuardrailResult:
    if len(str(text)) > max_chars:
        return GuardrailResult(False, "output exceeds local limit")
    return GuardrailResult(True)


def local_url(url: str) -> bool:
    parsed = urlparse(str(url))
    return parsed.hostname in {"localhost", "127.0.0.1", "::1"} or parsed.scheme == "file"


def paid_provider_configured(name: str, env: dict[str, str] | None = None) -> bool:
    """Return true only when a named blocked provider has a non-empty key."""
    provider = str(name or "").lower()
    if provider not in _PAID_PROVIDER_NAMES:
        return False
    env = env or {}
    provider_key = provider.upper().replace(".", "_")
    return any(
        provider_key in key.upper() and key.upper().endswith(("API_KEY", "_TOKEN", "_SECRET")) and bool(value)
        for key, value in env.items()
    )
