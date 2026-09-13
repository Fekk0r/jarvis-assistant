"""Ponytail -- the "lazy senior dev" minimal-code discipline, injected
into the self-coding loop so Jarvis's LLM writes the least code that
works instead of generating bloat.

Vendored from github.com/DietrichGebert/ponytail (MIT) under
vendor/ponytail/. We load its AGENTS.md ruleset verbatim and inject it
into the code-generation and self-review prompts; the decision ladder
(YAGNI -> reuse -> stdlib -> platform -> installed dep -> one line ->
minimum that works) is exactly what a self-evolving assistant needs to
keep its skills small and reviewable.
"""
from pathlib import Path

import config

PONYTAIL_DIR = Path(__file__).resolve().parent.parent / "vendor" / "ponytail"
AGENTS_MD = PONYTAIL_DIR / "AGENTS.md"


def enabled() -> bool:
    return bool(getattr(config, "PONYTAIL_ENABLED", True))


def load_ruleset() -> str:
    """Return the vendored minimalism ruleset text, or '' if missing."""
    if AGENTS_MD.is_file():
        try:
            return AGENTS_MD.read_text(encoding="utf-8", errors="replace").strip()
        except OSError:
            return ""
    return ""


def minimalism_instruction() -> str:
    """The decision-ladder block to prepend to code-generation prompts.
    Empty string when disabled or the vendored ruleset is absent."""
    if not enabled():
        return ""
    ruleset = load_ruleset()
    if not ruleset:
        return ""
    return (
        "Adopt the 'lazy senior dev' minimal-code discipline: the best "
        "code is the code never written. Before writing anything, stop at "
        "the first rung that holds --\n\n"
        f"{ruleset}\n"
    )
