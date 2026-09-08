"""Fast, fully offline, rule-based command parser -- the same style as
the original prototype's parse_command(), extended with window
management, file search, and plugin/self-learning intents.

Anything this doesn't recognize comes back as {"intent": "unknown"}
and JarvisAssistant falls back to the local LLM (llm_reasoner.py)
before finally treating it as open chat. That fallback is what lets
more natural phrasing work even though these rules are deliberately
simple and literal.
"""
import re

from config import WAKE_WORD, APPS


def parse_command(text: str, plugin_triggers=None):
    raw = text.lower().strip()

    if WAKE_WORD in raw:
        raw = raw.replace(WAKE_WORD, "").strip(" ,.!")

    if not raw:
        return {"intent": "unknown"}

    # Plugins get first refusal on anything they explicitly claim.
    if plugin_triggers:
        for trigger, plugin_name in plugin_triggers:
            if trigger in raw:
                return {"intent": "plugin", "plugin": plugin_name, "arg": raw}

    if "cancel shutdown" in raw or "cancel restart" in raw:
        return {"intent": "cancel_shutdown"}

    if any(word in raw for word in ["hello", "hi there", "hey jarvis", "hey"]):
        return {"intent": "greet"}

    if any(phrase in raw for phrase in ["who are you", "what are you"]):
        return {"intent": "identity"}

    if "what can you do" in raw or "what do you do" in raw:
        return {"intent": "help"}

    if any(phrase in raw for phrase in ["thank you", "thanks"]):
        return {"intent": "thanks"}

    if any(phrase in raw for phrase in ["goodbye", "good night", "see you later"]) or raw.strip() == "bye":
        return {"intent": "goodbye"}

    if "what time" in raw or raw.strip() == "time":
        return {"intent": "time"}

    if "date" in raw or "what day" in raw:
        return {"intent": "date"}

    if any(word in raw for word in ["system status", "stats", "cpu", "memory", "ram", "battery"]):
        return {"intent": "stats"}

    if "screenshot" in raw:
        return {"intent": "screenshot"}

    if "volume up" in raw or "louder" in raw:
        return {"intent": "volume_up"}

    if "volume down" in raw or "quieter" in raw:
        return {"intent": "volume_down"}

    if "mute" in raw or "unmute" in raw:
        return {"intent": "mute"}

    if "lock jarvis" in raw or "lock assistant" in raw:
        return {"intent": "assistant_lock"}

    if raw.strip() == "lock" or "lock computer" in raw or "lock screen" in raw or "lock windows" in raw:
        return {"intent": "lock"}

    if "shut down" in raw or "shutdown" in raw:
        return {"intent": "shutdown"}

    if "restart" in raw or "reboot" in raw:
        return {"intent": "restart"}

    # --- window management: "minimize chrome", "snap left edge", ... ---
    win_match = re.match(r"(minimize|maximize|close|focus|snap left|snap right) (.+)", raw)
    if win_match:
        action, target = win_match.groups()
        return {"intent": "window", "arg": {"action": action, "target": target.strip()}}

    if raw.strip() in ("list windows", "what's open", "show open windows"):
        return {"intent": "list_windows"}

    # --- file search / open ---
    file_match = re.match(r"(?:find|search for|open) (?:the )?(?:file|document) (.+)", raw)
    if file_match:
        return {"intent": "file_search", "arg": file_match.group(1).strip()}

    # --- plugin / self-learning management ---
    learn_match = re.match(r"(?:learn to|create a (?:plugin|skill) (?:that|to)) (.+)", raw)
    if learn_match:
        return {"intent": "generate_plugin", "arg": learn_match.group(1).strip()}

    if raw.strip() in ("list pending plugins", "list pending skills"):
        return {"intent": "list_pending_plugins"}

    approve_match = re.match(r"approve (?:plugin|skill) (.+)", raw)
    if approve_match:
        return {"intent": "approve_plugin", "arg": approve_match.group(1).strip()}

    reject_match = re.match(r"(?:reject|discard) (?:plugin|skill) (.+)", raw)
    if reject_match:
        return {"intent": "reject_plugin", "arg": reject_match.group(1).strip()}

    url_match = re.search(r"open (https?://\S+)", raw)
    if url_match:
        return {"intent": "open_url", "arg": url_match.group(1)}

    if raw.startswith("search for") or raw.startswith("search"):
        query = raw.split("search for", 1)[-1].strip() if "search for" in raw else raw.split("search", 1)[-1].strip()
        if query:
            return {"intent": "search", "arg": query}

    for app in APPS:
        if f"open {app}" in raw or (raw.startswith("open") and app in raw):
            return {"intent": "open_app", "arg": app}

    if "open" in raw:
        arg = raw.split("open", 1)[-1].strip()
        if arg:
            return {"intent": "open_app", "arg": arg}

    if "stop listening" in raw:
        return {"intent": "stop_listening"}

    if "start listening" in raw:
        return {"intent": "start_listening"}

    if raw.strip() == "help":
        return {"intent": "help"}

    return {"intent": "unknown", "arg": raw}
