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


def _has_word(raw: str, word: str) -> bool:
    """True if `word` appears in `raw` as a whole word (not as a
    substring of another word). Prevents "hey" matching "they", "date"
    matching "update", "ram" matching "program", "mute" matching
    "commute", etc."""
    return re.search(rf"\b{re.escape(word)}\b", raw) is not None


def _has_any_word(raw: str, words) -> bool:
    return any(_has_word(raw, w) for w in words)


def _extract_url(text: str):
    """Pull the first http(s) URL out of `text` preserving its case
    (URL paths are case-sensitive). Returns None if none found."""
    m = re.search(r"https?://\S+", text or "")
    if not m:
        return None
    return m.group(0).strip(".,)!\"'")


def parse_command(text: str, plugin_triggers=None):
    raw = text.lower().strip()
    orig = text.strip()

    if WAKE_WORD in raw:
        raw = raw.replace(WAKE_WORD, "").strip(" ,.!")
        orig = re.sub(re.escape(WAKE_WORD), "", orig, flags=re.IGNORECASE).strip(" ,.!")

    if not raw:
        return {"intent": "unknown"}

    # Plugins get first refusal on anything they explicitly claim.
    if plugin_triggers:
        for trigger, plugin_name in plugin_triggers:
            if trigger in raw:
                return {"intent": "plugin", "plugin": plugin_name, "arg": raw}

    if "cancel shutdown" in raw or "cancel restart" in raw:
        return {"intent": "cancel_shutdown"}

    if _has_any_word(raw, ["hello", "hi", "hey", "greetings", "good morning", "good afternoon", "good evening"]):
        return {"intent": "greet"}

    # "what are you" needs a word boundary so it doesn't swallow
    # "what are your skills" (that's a list_skills query).
    if "who are you" in raw or re.search(r"\bwhat are you\b", raw):
        return {"intent": "identity"}

    if "what can you do" in raw or "what do you do" in raw:
        return {"intent": "help"}

    if any(phrase in raw for phrase in ["thank you", "thanks"]):
        return {"intent": "thanks"}

    if any(phrase in raw for phrase in ["goodbye", "good night", "see you later"]) or raw.strip() == "bye":
        return {"intent": "goodbye"}

    if "what time" in raw or raw.strip() == "time":
        return {"intent": "time"}

    if _has_word(raw, "date") or "what day" in raw or "what's today" in raw or raw.strip() in ("date", "day", "today"):
        return {"intent": "date"}

    if "system status" in raw or _has_any_word(raw, ["stats", "cpu", "memory", "ram", "battery"]):
        return {"intent": "stats"}

    if "screenshot" in raw:
        return {"intent": "screenshot"}

    if "volume up" in raw or _has_word(raw, "louder"):
        return {"intent": "volume_up"}

    if "volume down" in raw or _has_word(raw, "quieter"):
        return {"intent": "volume_down"}

    if _has_any_word(raw, ["mute", "unmute"]):
        return {"intent": "mute"}

    if "lock jarvis" in raw or "lock assistant" in raw or "lock yourself" in raw:
        return {"intent": "assistant_lock"}

    if raw.strip() == "lock" or any(p in raw for p in ["lock computer", "lock the computer", "lock screen", "lock windows"]):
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

    # --- memory (facts / episodes) ---
    if any(p in raw for p in ["what's on my screen", "what is on my screen", "whats on my screen", "read my screen", "read the screen"]):
        return {"intent": "read_screen"}

    if any(p in raw for p in ["what did we do", "recent activity", "what have i done", "what have we done", "recent events", "what's new"]):
        return {"intent": "recent_episodes"}

    remember_match = re.match(r"remember (?:that )?(.+)", raw)
    if remember_match:
        return {"intent": "remember_fact", "arg": remember_match.group(1).strip()}

    forget_match = re.match(r"forget (.+)", raw)
    if forget_match:
        return {"intent": "forget_fact", "arg": forget_match.group(1).strip()}

    if any(p in raw for p in ["list skills", "what skills do you have", "list your skills", "what are your skills", "show skills"]):
        return {"intent": "list_skills"}

    recall_match = re.match(r"(?:what is|what's|whats|what are|do you remember|recall) (.+)", raw)
    if recall_match:
        return {"intent": "recall_fact", "arg": recall_match.group(1).strip()}

    # --- reminders / timers ---
    if any(p in raw for p in ["list reminders", "show reminders", "list timers", "show timers"]):
        return {"intent": "list_reminders"}

    cancel_match = re.match(r"(?:cancel|delete|remove) (?:reminder|timer|the reminder) (.+)", raw)
    if cancel_match:
        return {"intent": "cancel_reminder", "arg": cancel_match.group(1).strip()}

    if raw.strip() in ("cancel all reminders", "clear reminders", "clear all reminders"):
        return {"intent": "cancel_all_reminders"}

    timer_match = re.match(r"(?:set )?a timer (?:for )?(.+)", raw)
    if timer_match:
        return {"intent": "timer", "arg": timer_match.group(1).strip()}

    remind_match = re.match(r"remind me (?:to|that|about|in|at|on)? ?(.+)", raw)
    if remind_match:
        return {"intent": "remind", "arg": remind_match.group(1).strip()}

    # --- scheduled automations (recurring) ---
    schedule_match = re.match(
        r"every\s+(?:weekdays?|weekends?|weekday|weekend|daily|day|monday|tuesday|wednesday|thursday|friday|saturday|sunday|mon|tue|wed|thu|fri|sat|sun|\d+\s*(?:seconds?|minutes?|hours?)|hour)\b",
        raw, re.IGNORECASE)
    if schedule_match:
        return {"intent": "schedule", "arg": raw}

    if any(p in raw for p in ["list schedules", "show schedules", "list automations", "show automations"]):
        return {"intent": "list_schedules"}

    cancel_sched = re.match(r"(?:cancel|delete|remove) (?:schedule|automation) (.+)", raw)
    if cancel_sched:
        return {"intent": "cancel_schedule", "arg": cancel_sched.group(1).strip()}

    # --- RAG over local documents ---
    doc_match = re.match(r"(?:search|look in) my (?:files|documents|docs|notes) for (.+)", raw)
    if doc_match:
        return {"intent": "ask_documents", "arg": doc_match.group(1).strip()}

    doc_ask = re.match(r"what does my (.+?) say(?: about (.+))?", raw)
    if doc_ask:
        target = doc_ask.group(1).strip()
        topic = (doc_ask.group(2) or "").strip()
        query = f"{target} {topic}".strip()
        return {"intent": "ask_documents", "arg": query}

    # --- diagnostics / maintenance ---
    if any(p in raw for p in ["run diagnostics", "self check", "check yourself", "system check", "run a self test", "what's wrong with you", "diagnose"]):
        return {"intent": "doctor"}

    if any(p in raw for p in ["reindex my files", "reindex files", "reindex documents", "rescan my files", "rescan documents", "refresh file index"]):
        return {"intent": "reindex"}

    # --- self-evolution / suggestions ---
    if any(p in raw for p in ["analyze my activity", "what patterns do you see", "what should i automate", "self improve", "evolve", "any suggestions", "do you have any suggestions", "what suggestions", "list suggestions"]):
        if any(p in raw for p in ["any suggestions", "do you have any suggestions", "what suggestions", "list suggestions"]):
            return {"intent": "list_suggestions"}
        return {"intent": "analyze_activity"}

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

    # --- skill acquisition from the open web (agent reach) ---
    fetch_url = re.match(
        r"(?:fetch|download|get|install|grab|pull) (?:a |an |the )?(?:skill|plugin|agent) "
        r"(?:from |at )?(https?://\S+)", raw)
    if fetch_url:
        return {"intent": "fetch_skill", "arg": _extract_url(orig)}

    fetch_find = re.match(
        r"(?:find|search for|look for|get|download|fetch) (?:me )?(?:a |an )?"
        r"(?:skill|plugin|agent) (?:for|to|that|which|who can|that can|to help me) (.+)", raw)
    if fetch_find:
        return {"intent": "fetch_skill", "arg": fetch_find.group(1).strip()}

    ingest_match = re.match(
        r"(?:ingest|index|add to (?:my |the )?(?:files|knowledge)|read into memory|remember this page) "
        r"(https?://\S+)", raw)
    if ingest_match:
        return {"intent": "ingest_url", "arg": _extract_url(orig)}

    url_match = re.search(r"open (https?://\S+)", raw)
    if url_match:
        return {"intent": "open_url", "arg": _extract_url(orig)}

    if raw.startswith("search for") or raw.startswith("search ") or raw.startswith("google "):
        if "search for" in raw:
            query = raw.split("search for", 1)[-1].strip()
        elif raw.startswith("google "):
            query = raw[len("google "):].strip()
        else:
            query = raw.split("search", 1)[-1].strip()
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
