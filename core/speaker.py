"""Text-to-speech worker running on its own thread so the rest of the
assistant never blocks waiting for speech playback."""
import queue
import threading
import time

try:
    import pyttsx3
except ImportError:
    pyttsx3 = None

from core.logging_utils import add_log


class Speaker:
    def __init__(self, on_state_change=None):
        """on_state_change(speaking: bool) lets the GUI orb animate
        while Jarvis is talking. Optional -- pass None to skip it."""
        self.queue = queue.Queue()
        self.enabled = True
        self.on_state_change = on_state_change
        self.thread = threading.Thread(target=self._worker, daemon=True)
        self.thread.start()

    def _set_speaking(self, speaking: bool):
        if self.on_state_change:
            try:
                self.on_state_change(speaking)
            except Exception:
                pass

    def _worker(self):
        if pyttsx3 is None:
            # Voice replies are optional: run silently (just drain the
            # queue) so the assistant keeps working without text-to-speech.
            add_log("tts", "pyttsx3 not installed; voice replies disabled.")
            while True:
                self.queue.get()
            return

        engine = None
        while engine is None:
            try:
                engine = pyttsx3.init()
                engine.setProperty("rate", 178)
            except Exception as e:
                add_log("tts", f"TTS init failed: {e}")
                time.sleep(2)

        while True:
            text = self.queue.get()

            if not self.enabled:
                continue

            try:
                self._set_speaking(True)
                engine.say(text)
                engine.runAndWait()
            except Exception as e:
                add_log("tts", f"TTS error: {e}")
            finally:
                self._set_speaking(False)

    def speak(self, text: str):
        add_log("assistant", text)
        self.queue.put(text)
