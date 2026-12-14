"""Self-evolution: watch what the user does and improve Jarvis on its own.

Two behaviors, both fully automatic (technical controls, no prompts):

1. Pattern detection -- count episodes by category; when a category
   repeats enough (config.PATTERN_THRESHOLD), record a suggestion in
   memory ("You've trimmed videos 8 times -- I can write a skill for
   that.").

2. Skill authoring -- for a repeated category that isn't a built-in
   informational command, ask the local LLM to draft a skill, then run
   it through SkillManager (scan -> trial -> install -> rollback). The
   generated skill is origin='generated', so the origin policy keeps it
   to files/screen only (no shell/network from the LLM). Authoring runs
   on a background thread so it never blocks the UI.

If the LLM or the skill manager is unavailable, evolution degrades to
suggestions only -- it never crashes the assistant.
"""
import threading

import config
from core.logging_utils import add_log

# Informational / built-in intents that don't represent a repeatable
# *task* worth automating.
NOISE_CATEGORIES = {
    "", None, "unknown", "chat", "greet", "thanks", "goodbye", "help",
    "identity", "time", "date", "stats", "list_skills", "recent_episodes",
    "list_reminders", "list_windows", "list_schedules", "list_suggestions",
    "list_pending_plugins", "read_screen", "analyze_activity",
    "forget_fact", "recall_fact", "remember_fact", "cancel_reminder",
    "cancel_all_reminders", "cancel_schedule",
}

SKILL_TEMPLATE = (
    'PLUGIN_NAME = "auto_skill"\n'
    'TRIGGERS = ["phrase that activates this", "another phrase"]\n'
    "def handle(text, context) -> dict:\n"
    '    return {"success": True, "message": "..."}\n'
)


class EvolutionEngine:
    def __init__(self, memory, llm=None, skill_manager=None,
                 enabled=True, threshold=5, auto_install=True, on_notify=None):
        self.memory = memory
        self.llm = llm
        self.skill_manager = skill_manager
        self.enabled = enabled
        self.threshold = threshold
        self.auto_install = auto_install
        self.on_notify = on_notify
        self._authoring = set()  # categories currently being authored

    def _notify(self, message):
        if self.on_notify:
            try:
                self.on_notify(message)
            except Exception:
                pass

    # ------------------------------------------------------- detection
    def patterns(self):
        """Return repeated categories, sorted by count, noise filtered."""
        counts = self.memory.episode_counts()
        return [(cat, n) for cat, n in counts.items()
                if cat not in NOISE_CATEGORIES and n >= max(1, self.threshold)]

    def propose(self):
        """Turn detected patterns into stored suggestions. Returns the
        number of new suggestions created."""
        created = 0
        for cat, n in self.patterns():
            prefix = f"Used '{cat}' {n} times"
            if self.memory.suggestion_exists("automation", prefix):
                continue
            self.memory.add_suggestion(
                "automation",
                f"{prefix} -- I can write a skill to automate it. Say 'analyze my activity'.",
            )
            created += 1
        return created

    # -------------------------------------------------- episode hook
    def maybe_evolve(self, category, summary):
        """Called after every episode is logged. Cheap path: counts +
        suggestions. Expensive path (LLM authoring) is deferred to a
        background thread so the UI never blocks."""
        if not self.enabled:
            return
        if category in NOISE_CATEGORIES:
            return
        self.propose()

        if not (self.auto_install and self.llm is not None and self.skill_manager is not None):
            return
        counts = self.memory.episode_counts()
        n = counts.get(category, 0)
        if n < self.threshold or category in self._authoring:
            return
        if self.memory.suggestion_exists("skill", f"Auto skill for '{category}'"):
            return

        self._authoring.add(category)
        self.memory.add_suggestion("skill", f"Auto skill for '{category}'")
        threading.Thread(target=self._author, args=(category,), daemon=True).start()

    def _describe(self, category):
        episodes = self.memory.recent_episodes(
            limit=config.EVOLUTION_MAX_EPISODE_SAMPLES, category=category)
        examples = [e["summary"] for e in episodes]
        if not examples:
            examples = [f"tasks related to '{category}'"]
        return f"a skill to help with these repeated requests: " + "; ".join(
            f'"{e}"' for e in examples)

    def _author(self, category):
        try:
            code = self.llm.generate_plugin(self._describe(category), SKILL_TEMPLATE)
        except Exception as e:
            add_log("evolution", f"LLM authoring failed for '{category}': {e}")
            self._authoring.discard(category)
            return
        if not code:
            add_log("evolution", f"LLM produced no code for '{category}'.")
            self._authoring.discard(category)
            return

        safe = "".join(c if c.isalnum() else "_" for c in str(category))[:30].strip("_") or "auto_skill"
        try:
            result = self.skill_manager.install(f"auto_{safe}", code, origin="generated")
        except Exception as e:
            result = {"success": False, "status": "failed", "message": str(e)}

        add_log("evolution", f"Auto-authored skill for '{category}': {result}")
        # Mark the suggestion done (installed) or leave it open (failed).
        for s in self.memory.list_suggestions():
            if s["text"] == f"Auto skill for '{category}'":
                self.memory.set_suggestion_status(s["id"], "done" if result.get("success") else "open")
        self._authoring.discard(category)

        # Tell the user this happened -- a self-coding agent should be
        # visible about what it just did.
        if result.get("success"):
            self._notify(f"I noticed you do this often, so I wrote and installed a new skill for it: {result.get('message', '')}")
        else:
            self._notify(f"I tried to write a skill for '{category}' but it failed and was rolled back.")
