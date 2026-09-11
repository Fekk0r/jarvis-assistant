"""Top-level orchestrator tying speech, face auth, the LLM, plugins and
the action executor together. The GUI and the optional web dashboard
both talk to a single instance of this class.
"""
import json
import re
import threading
import time

from core.logging_utils import add_log
from core.speaker import Speaker
from core.face_auth import FaceAuthenticator
from core.speech_listener import SpeechListener
from core.intent_parser import parse_command
from core.action_executor import ActionExecutor
from core.plugin_loader import PluginLoader
from core.file_search import FileIndex
from core import llm_reasoner
import config


KNOWN_INTENTS = [
    "greet", "time", "date", "stats", "screenshot", "volume_up", "volume_down",
    "mute", "lock", "assistant_lock", "shutdown", "restart", "cancel_shutdown",
    "open_url", "search", "open_app", "help", "window", "list_windows",
    "file_search", "generate_plugin", "list_pending_plugins", "approve_plugin",
    "reject_plugin", "identity", "thanks", "goodbye",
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
        self.plugins = PluginLoader(config.PLUGINS_DIR)

        apps = dict(config.APPS)
        apps.update(config.load_custom_apps())

        self.executor = ActionExecutor(
            data_dir=config.DATA_DIR,
            apps=apps,
            file_index=self.file_index,
            plugin_loader=self.plugins,
            llm_reasoner=llm_reasoner,
            config=config,
        )

        self.pending = None
        self.voice_enabled = True
        self.assistant_locked = False
        self.chat_history = self._load_chat_history()
        self._history_lock = threading.Lock()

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
        add_log("system", "Jarvis assistant started.")

    def reload_plugins(self):
        self.plugins.load_all()

    def handle_text(self, text: str, source: str = "ui"):
        if not text or not text.strip():
            return {"success": False, "message": "Empty command."}

        if self.assistant_locked:
            return {"success": False, "message": "Jarvis is locked. Unlock it to continue."}

        add_log(source, text)
        low = text.lower().strip()
        with self._history_lock:
            self.chat_history.append({"role": "user", "content": text})

        # A pending dangerous action waits for an explicit yes/no. Match
        # only a *whole* short affirmation/negation so a reply like "no
        # problem, open notepad" can't accidentally cancel a shutdown, or
        # "yes, tell me a joke" can't accidentally confirm one.
        if self.pending and re.fullmatch(r"(yes|yep|yeah|confirm|proceed|do it|go ahead|ok|okay|sure)[.! ]*", low):
            result = self.executor.execute(self.pending, self.face.get_user(), confirmed=True)
            self.pending = None
            return self._finish(result)

        if self.pending and re.fullmatch(r"(no|nope|cancel|stop|abort|never ?mind)[.! ]*", low):
            self.pending = None
            return self._finish({"success": True, "message": "Cancelled."})

        self.on_state_change("thinking")
        intent_data = parse_command(text, plugin_triggers=self.plugins.triggers())

        if intent_data.get("intent") == "unknown" and config.USE_LLM_FALLBACK:
            llm_intent = llm_reasoner.classify_intent(low, KNOWN_INTENTS, model=config.OLLAMA_MODEL)
            if llm_intent and llm_intent.get("intent") not in (None, "chat", "unknown"):
                intent_data = llm_intent

        if intent_data.get("intent") in ("unknown", None, "chat"):
            with self._history_lock:
                history = self.chat_history[-config.CHAT_HISTORY_CONTEXT:]
            reply = llm_reasoner.chat_reply(
                text,
                model=config.OLLAMA_MODEL,
                history=history,
                source=source,
            )
            return self._finish({"success": True, "message": reply})

        result = self.executor.execute(intent_data, self.face.get_user(), confirmed=False)

        if result.get("needs_confirmation"):
            self.pending = intent_data
            return self._finish({
                **result,
                "message": "This is a dangerous action. Say or type confirm to proceed.",
            })

        if result.get("signal") == "stop_listening":
            self.voice_enabled = False
        elif result.get("signal") == "start_listening":
            self.voice_enabled = True
        elif result.get("signal") == "assistant_lock":
            self.assistant_locked = True

        return self._finish(result)

    def _finish(self, result):
        message = result.get("message", "Done.")
        self.speaker.speak(message)
        add_log("action", message)
        with self._history_lock:
            self.chat_history.append({"role": "assistant", "content": message})
            self._save_chat_history()
        return result

    def voice_loop(self):
        if self.speech is None:
            return
        self.speech.calibrate()

        while True:
            if not self.voice_enabled or self.assistant_locked:
                time.sleep(1)
                continue

            self.on_state_change("listening")
            heard = self.speech.listen(timeout=5, phrase_time_limit=8)
            self.on_state_change("idle")

            if heard and (config.WAKE_WORD in heard or config.ALWAYS_ON_MIC):
                self.handle_text(heard, source="voice")
