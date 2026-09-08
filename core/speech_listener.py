"""Offline speech-to-text.

The original prototype used SpeechRecognition's recognize_google(),
which needs the internet, with a comment flagging it for an offline
replacement later. This is that replacement: SpeechRecognition's
Microphone + silence-based segmentation still does the job of
figuring out when you start/stop talking (that part needs no
internet), but transcription itself now runs fully locally through
faster-whisper.
"""
import time

import numpy as np

from core.logging_utils import add_log

try:
    import speech_recognition as sr
except ImportError:
    sr = None

try:
    from faster_whisper import WhisperModel
except ImportError:
    WhisperModel = None


class SpeechListener:
    def __init__(self, model_size="base", device="cpu", compute_type="int8", language=None):
        if sr is None:
            raise RuntimeError("Install SpeechRecognition + PyAudio: pip install SpeechRecognition PyAudio")

        self.language = language
        self.recognizer = sr.Recognizer()
        self.recognizer.dynamic_energy_threshold = True
        self.recognizer.pause_threshold = 0.8

        try:
            self.microphone = sr.Microphone()
        except Exception as e:
            self.microphone = None
            add_log("voice", f"Microphone unavailable: {e}")

        self.model = None
        if WhisperModel is not None:
            add_log("voice", f"Loading Whisper model '{model_size}' ({device}/{compute_type})...")
            try:
                self.model = WhisperModel(model_size, device=device, compute_type=compute_type)
                add_log("voice", "Whisper model ready.")
            except Exception as e:
                add_log("voice", f"Whisper load failed: {e}")
        else:
            add_log("voice", "faster-whisper not installed: pip install faster-whisper")

    def calibrate(self):
        if self.microphone is None:
            return
        try:
            with self.microphone as source:
                self.recognizer.adjust_for_ambient_noise(source, duration=1.2)
            add_log("voice", "Microphone calibrated.")
        except Exception as e:
            add_log("voice", f"Mic calibration error: {e}")

    def listen(self, timeout=5, phrase_time_limit=8) -> str:
        if self.microphone is None or self.model is None:
            time.sleep(1)
            return ""

        try:
            with self.microphone as source:
                audio = self.recognizer.listen(
                    source, timeout=timeout, phrase_time_limit=phrase_time_limit
                )
        except sr.WaitTimeoutError:
            return ""
        except Exception as e:
            add_log("voice", f"Listen error: {e}")
            return ""

        try:
            raw = audio.get_raw_data(convert_rate=16000, convert_width=2)
            audio_np = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0

            segments, _info = self.model.transcribe(
                audio_np, language=self.language, beam_size=1
            )
            return " ".join(seg.text for seg in segments).strip().lower()
        except Exception as e:
            add_log("voice", f"Whisper transcription error: {e}")
            return ""
