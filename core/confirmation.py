"""Confirmation matching for dangerous actions (shutdown / restart).

When the assistant parses a dangerous intent it asks the user to
confirm. The reply can come from typing ("confirm") or from voice --
and voice input always arrives with the wake word attached ("jarvis
confirm"), because voice_loop() only forwards phrases containing the
wake word. These helpers normalize both cases and match a whole,
short affirmation/negation, so a reply like "yes, tell me a joke"
can't accidentally confirm a shutdown (or "no problem, open notepad"
can't accidentally cancel one).

Kept dependency-free (stdlib only) so it can be unit-tested without
installing PySide6 / faster-whisper / pyttsx3 / etc.
"""
import re

import config

_AFFIRM = re.compile(r"(?:yes|yep|yeah|confirm|proceed|do it|go ahead|ok|okay|sure)[.!? ]*")
_DENY = re.compile(r"(?:no|nope|cancel|stop|abort|never ?mind)[.!? ]*")


def strip_wake_word(text: str) -> str:
    """Remove the wake word wherever it appears as a whole word
    ("jarvis confirm" -> "confirm", "confirm jarvis" -> "confirm"),
    case-insensitively. Whole-word matching avoids chopping "jarvis"
    out of a larger word."""
    if config.WAKE_WORD:
        text = re.sub(
            rf"\b{re.escape(config.WAKE_WORD)}\b",
            " ",
            text,
            flags=re.IGNORECASE,
        )
    return text.strip(" ,.!?")


def is_affirm(text: str) -> bool:
    """True if `text` is a whole, short confirmation."""
    return bool(_AFFIRM.fullmatch(strip_wake_word(text.lower())))


def is_deny(text: str) -> bool:
    """True if `text` is a whole, short cancellation."""
    return bool(_DENY.fullmatch(strip_wake_word(text.lower())))
