"""Top-level orchestrator tying speech, face auth, the LLM, plugins and
the action executor together. The GUI and the optional web dashboard
both talk to a single instance of this class.
"""
import json
import threading
import time
from pathlib import Path

from core.logging_utils import add_log
from core.confirmation import is_affirm, is_deny
from core.speaker import Speaker
from core.face_auth import FaceAuthenticator
from core.speech_listener import SpeechListener
from core.intent_parser import parse_command
from core.action_executor import ActionExecutor
from core.plugin_loader import PluginLoader
from core.file_search import FileIndex
from core.memory import MemoryStore
from core.skill_manager import SkillManager
from core.reminders import ReminderManager
from core.knowledge import KnowledgeBase
from core.automation import AutomationManager
from core.evolution import EvolutionEngine
from core import llm_reasoner
import config


KNOWN_INTENTS = [
    "greet", "time", "date", "stats", "screenshot", "volume_up", "volume_down",
    "mute", "lock", "assistant_lock", "shutdown", "restart", "cancel_shutdown",
    "open_url", "search", "open_app", "help", "window", "list_windows",
    "file_search", "generate_plugin", "list_pending_plugins", "approve_plugin",
    "reject_plugin", "identity", "thanks", "goodbye",
    "remember_fact", "recall_fact", "forget_fact", "recent_episodes",
    "list_skills", "read_screen",
    "remind", "timer", "list_reminders", "cancel_reminder", "cancel_all_reminders",
    "schedule", "list_schedules", "cancel_schedule",
    "ask_documents", "analyze_activity", "list_suggestions",
    "doctor", "reindex", "fetch_skill", "ingest_url",
]


class JarvisAssistant:
    def __init__(self, on_state_change=None):
        """on_state_change(state: str) is called with 'idle' | 'listening'
        | 'thinking' | 'speaking' so the GUI orb can react to it."""
        self.on_state_change = on_state_change or (lambda state: None)

        self.speaker = Speaker(on_state_change=self._on_speaking_change)
        self.face = FaceAuthenticator(
            config.DATA_DIR,
            confidence_threshold=config.FACE_CONFIDENCE,
            auth_timeout=config.AUTH_TIMEOUT,
        )

        try:
            self.speech = SpeechListener(
                model_size=config.WHISPER_MODEL_SIZE,
                language=config.WHISPER_LANGUAGE,
            )
        except Exception as e:
            add_log("voice", f"Speech listener disabled: {e}")
            self.speech = None

        self.file_index = FileIndex(
            folders=config.FILE_SEARCH_FOLDERS,
            refresh_seconds=config.FILE_INDEX_REFRESH_SECONDS,
        )

        # Long-term memory (SQLite) + semantic retrieval via local Ollama
        # embeddings when available, keyword search otherwise.
        self.memory = MemoryStore(config.DATA_DIR / config.MEMORY_DB)
        if config.EMBED_ENABLED:
            try:
                from core.embeddings import OllamaEmbedder
                # model + host resolve through the router (config EMBED_MODEL / OLLAMA_HOST)
                self.memory.embedder = OllamaEmbedder()
            except Exception as e:
                add_log("memory", f"embeddings disabled: {e}")

        self.plugins = PluginLoader(config.PLUGINS_DIR)
        self.skill_manager = SkillManager(
            self.plugins,
            memory=self.memory,
            autonomy_level=config.AUTONOMY_LEVEL,
            # ECC-style fresh-context self-review of non-user skills before
            # they run. None result (LLM down) is treated as "no review".
            reviewer=(llm_reasoner.review_plugin if config.SELF_REVIEW_SKILLS else None),
        )

        # Layered long-term memory (TencentDB Agent Memory port): records
        # L0 conversations, distills L1 facts / L2 scenes / L3 persona in
        # the background, and recalls them before answering.
        self.layered = None
        if config.TENCENT_MEMORY_ENABLED:
            try:
                from core.tencent_memory import LayeredMemory
                self.layered = LayeredMemory(self.memory)
            except Exception as e:
                add_log("memory", f"layered memory disabled: {e}")

        # Timers/reminders: a persistent scheduler that speaks when a
        # reminder comes due.
        self.reminders = ReminderManager(self.memory, on_due=self._on_reminder_due)

        apps = dict(config.APPS)
        apps.update(config.load_custom_apps())

        self.executor = ActionExecutor(
            data_dir=config.DATA_DIR,
            apps=apps,
            file_index=self.file_index,
            plugin_loader=self.plugins,
            llm_reasoner=llm_reasoner,
            config=config,
            memory=self.memory,
            skill_manager=self.skill_manager,
            reminders=self.reminders,
        )

        # RAG over local files (reuses the memory embedder, if any).
        home = Path(config.BASE_DIR).home()
        self.knowledge = KnowledgeBase(
            folders=[home / f for f in config.KNOWLEDGE_FOLDERS],
            memory=self.memory,
            embedder=getattr(self.memory, "embedder", None),
            chunk_size=config.KNOWLEDGE_CHUNK_SIZE,
            chunk_overlap=config.KNOWLEDGE_CHUNK_OVERLAP,
        )
        self.executor.knowledge = self.knowledge

        # Scheduled automations fire stored intents when due.
        self.automation = AutomationManager(
            self.memory,
            runner=lambda intent_data: self.executor.execute(intent_data, "schedule", confirmed=False),
            dangerous=config.DANGEROUS_INTENTS,
            poll_seconds=config.SCHEDULE_POLL_SECONDS,
        )
        self.executor.automation = self.automation

        # Self-evolution: repeated activity -> suggestions + auto-authored
        # skills (through the same pipeline).
        self.evolution = EvolutionEngine(
            self.memory,
            llm=llm_reasoner if config.USE_LLM_FALLBACK else None,
            skill_manager=self.skill_manager,
            enabled=config.EVOLUTION_ENABLED,
            threshold=config.PATTERN_THRESHOLD,
            auto_install=config.EVOLUTION_AUTO_INSTALL,
            on_notify=self._evolution_notify,
        )
        self.executor.evolution = self.evolution

        self.pending = None
        self.voice_enabled = True
        self.assistant_locked = False
        self.hotkey = None
        self.chat_history = self._load_chat_history()
        self._history_lock = threading.Lock()
        self._state_lock = threading.Lock()

    def _on_speaking_change(self, speaking):
        self.on_state_change("speaking" if speaking else "idle")

    def _load_chat_history(self):
        path = config.DATA_DIR / "chat_history.json"
        if not path.exists():
            return []
        try:
            history = json.loads(path.read_text(encoding="utf-8"))
            return history[-config.CHAT_HISTORY_LIMIT:]
        except Exception as e:
            add_log("system", f"Could not load chat history: {e}")
            return []

    def _save_chat_history(self):
        path = config.DATA_DIR / "chat_history.json"
        try:
            trimmed = self.chat_history[-config.CHAT_HISTORY_LIMIT:]
            path.write_text(json.dumps(trimmed), encoding="utf-8")
        except Exception as e:
            add_log("system", f"Could not save chat history: {e}")

    def start(self):
        self.face.start()
        threading.Thread(target=self.voice_loop, daemon=True).start()
        self.reminders.start()
        self.automation.start()
        # First-time file index can be slow; do it off the main thread.
        threading.Thread(target=self._index_knowledge, daemon=True).start()

        if config.PUSH_TO_TALK_ENABLED:
            try:
                from core.hotkey import GlobalHotkey
                self.hotkey = GlobalHotkey(config.PUSH_TO_TALK_HOTKEY, callback=self._hotkey_trigger)
                if self.hotkey.start():
                    add_log("system", f"Push-to-talk hotkey registered: {config.PUSH_TO_TALK_HOTKEY}")
            except Exception as e:
                add_log("system", f"Push-to-talk hotkey unavailable: {e}")

        add_log("system", "Jarvis assistant started.")

    def _hotkey_trigger(self):
        """Push-to-talk: listen once and handle what was said."""
        if self.speech is None:
            return
        with self._state_lock:
            if self.assistant_locked:
                return
        self.on_state_change("listening")
        heard = self.speech.listen(timeout=5, phrase_time_limit=10)
        self.on_state_change("idle")
        if heard:
            self.handle_text(heard, source="voice")

    def _log_episode(self, category, summary):
        try:
            self.memory.log_episode(summary, category=category)
        except Exception as e:
            add_log("memory", f"episode log failed: {e}")
        # Feed the self-evolution loop (cheap path; authoring is deferred).
        try:
            self.evolution.maybe_evolve(category, summary)
        except Exception as e:
            add_log("evolution", f"maybe_evolve failed: {e}")

    def _index_knowledge(self):
        try:
            self.knowledge.index_files()
        except Exception as e:
            add_log("knowledge", f"initial indexing failed: {e}")

    def _on_reminder_due(self, text, reminder):
        self.speaker.speak(f"Reminder: {text}")
        add_log("reminders", f"Reminder fired: {text}")
        try:
            self.memory.log_episode(f"Reminder fired: {text}", category="reminder")
        except Exception:
            pass

    def _evolution_notify(self, message):
        """Surface self-evolution events (skill authored/installed/failed)
        to the user instead of only to the log."""
        add_log("evolution", message)
        self.speaker.speak(message)

    def reload_plugins(self):
        self.plugins.load_all()

    def handle_text(self, text: str, source: str = "ui"):
        if not text or not text.strip():
            return {"success": False, "message": "Empty command."}

        with self._state_lock:
            locked = self.assistant_locked
        if locked:
            return {"success": False, "message": "Jarvis is locked. Unlock it to continue."}

        add_log(source, text)
        low = text.lower().strip()
        with self._history_lock:
            self.chat_history.append({"role": "user", "content": text})

        # Layered memory (TencentDB port): record the turn; every N turns
        # distillation (L1 facts / L2 scenes / L3 persona) runs in the
        # background.
        if self.layered is not None:
            try:
                self.layered.on_turn("user", text, l1_every_n=config.TENCENT_L1_EVERY_N)
            except Exception as e:
                add_log("memory", f"turn recording failed: {e}")

        # A pending dangerous action waits for an explicit yes/no. Only a
        # whole short affirmation/negation counts (so "yes, tell me a joke"
        # can't confirm a shutdown), and the wake word is stripped first so
        # spoken replies ("jarvis confirm") work just like typed ones. The
        # decision is made under the state lock so two threads can't both
        # act on the same pending confirmation.
        with self._state_lock:
            pending = self.pending
            if pending is not None and is_affirm(low):
                self.pending = None
                decision = "confirm"
            elif pending is not None and is_deny(low):
                self.pending = None
                decision = "cancel"
            else:
                decision = None

        if decision == "confirm":
            result = self.executor.execute(pending, self.face.get_user(), confirmed=True)
            return self._finish(result)
        if decision == "cancel":
            return self._finish({"success": True, "message": "Cancelled."})

        self.on_state_change("thinking")
        intent_data = parse_command(text, plugin_triggers=self.plugins.triggers())

        if intent_data.get("intent") == "unknown" and config.USE_LLM_FALLBACK:
            llm_intent = llm_reasoner.classify_intent(low, KNOWN_INTENTS)
            if llm_intent and llm_intent.get("intent") not in (None, "chat", "unknown"):
                intent_data = llm_intent

        if intent_data.get("intent") in ("unknown", None, "chat"):
            with self._history_lock:
                history = self.chat_history[-config.CHAT_HISTORY_CONTEXT:]

            # Agent reach: when the question isn't a built-in command, the
            # agent researches it live on its own (search + fetch) and
            # answers from sources. Offline or "nothing found" falls back
            # to the plain local model, so chat always works.
            if config.AGENT_REACH_ENABLED:
                try:
                    from core import agent_reach
                    grounded = agent_reach.answer(text)
                except Exception as e:
                    add_log("web", f"agent reach failed: {e}")
                    grounded = None
                if grounded and grounded.get("success"):
                    self._log_episode("web", text)
                    return self._finish(grounded)

            # Recall relevant memories (top-down: persona -> scenes -> facts)
            # and let the local model answer with them in view.
            memory_ctx = ""
            if self.layered is not None:
                try:
                    memory_ctx = self.layered.compose_context(text)
                except Exception as e:
                    add_log("memory", f"memory recall failed: {e}")

            reply = llm_reasoner.chat_reply(
                text,
                history=history,
                source=source,
                context=memory_ctx,
            )
            self._log_episode("chat", text)
            return self._finish({"success": True, "message": reply})

        result = self.executor.execute(intent_data, self.face.get_user(), confirmed=False)

        if result.get("needs_confirmation"):
            with self._state_lock:
                self.pending = intent_data
            return self._finish({
                **result,
                "message": "This is a dangerous action. Say or type confirm to proceed.",
            })

        with self._state_lock:
            if result.get("signal") == "stop_listening":
                self.voice_enabled = False
            elif result.get("signal") == "start_listening":
                self.voice_enabled = True
            elif result.get("signal") == "assistant_lock":
                self.assistant_locked = True

        if result.get("success"):
            self._log_episode(intent_data.get("intent", "action"), text)

        return self._finish(result)

    def _finish(self, result):
        message = result.get("message", "Done.")
        self.speaker.speak(message)
        add_log("action", message)
        with self._history_lock:
            self.chat_history.append({"role": "assistant", "content": message})
            self._save_chat_history()
        if self.layered is not None:
            try:
                self.layered.record("assistant", message)
            except Exception as e:
                add_log("memory", f"assistant turn recording failed: {e}")
        return result

    def voice_loop(self):
        if self.speech is None:
            return
        self.speech.calibrate()

        while True:
            with self._state_lock:
                enabled = self.voice_enabled
                locked = self.assistant_locked
            if not enabled or locked:
                time.sleep(1)
                continue

            self.on_state_change("listening")
            heard = self.speech.listen(timeout=5, phrase_time_limit=8)
            self.on_state_change("idle")

            if heard and (config.WAKE_WORD in heard or config.ALWAYS_ON_MIC):
                self.handle_text(heard, source="voice")
