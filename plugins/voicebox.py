"""Voicebox -- local AI voice studio (TTS) via the vendored Voicebox
backend (github.com/jamiepine/voicebox, MIT; Python FastAPI backend kept
under vendor/voicebox/backend/).

The Voicebox desktop app runs a local FastAPI server (default port 8000).
This plugin talks to it so Jarvis can synthesize speech with a cloned
voice / TTS engine (qwen, kokoro, chatterbox, luxtts, ...) instead of the
built-in pyttsx3 voice.

Say or type:
    "voicebox status"              -- is the backend up? (GET /health)
    "speak with voicebox <text>"   -- synthesize text (POST /speak)

Declares network only. If the backend isn't running it answers with setup
steps instead of crashing. Install: download Voicebox from its GitHub
releases, or run the backend manually (uvicorn on vendor/voicebox/backend).
"""
try:
    import requests
except ImportError:  # Optional until the Voicebox bridge is actually used.
    class _MissingRequests:
        class exceptions:
            HTTPError = RuntimeError

        @staticmethod
        def get(*args, **kwargs):
            raise RuntimeError("requests is not installed")

        @staticmethod
        def post(*args, **kwargs):
            raise RuntimeError("requests is not installed")

    requests = _MissingRequests()

import config

PERMISSIONS = ["network"]
PLUGIN_NAME = "voicebox"
TRIGGERS = ["voicebox", "voice box"]

BASE = getattr(config, "VOICEBOX_URL", "http://localhost:8000").rstrip("/")


def _status():
    try:
        resp = requests.get(f"{BASE}/health", timeout=5)
        resp.raise_for_status()
        data = resp.json()
        return True, f"Voicebox backend is up at {BASE} (status {data.get('status', 'ok')})."
    except Exception as e:
        return False, f"Voicebox backend is not reachable at {BASE}: {e}"


def _speak(text: str):
    try:
        resp = requests.post(
            f"{BASE}/speak",
            json={"text": text, "profile": None},
            timeout=60,
        )
        resp.raise_for_status()
        data = resp.json()
        status = data.get("status", "generating")
        gid = data.get("id", "?")
        audio = data.get("audio_path") or ""
        msg = f"Synthesized '{text[:60]}' (generation {gid}, status {status})."
        if audio:
            msg += f" Audio: {audio}"
        return True, msg
    except requests.exceptions.HTTPError as e:
        return False, f"Voicebox rejected the request: {e}"
    except Exception as e:
        return False, f"Voicebox speak failed: {e}"


def handle(text, context):
    t = text.lower().strip()

    if "status" in t or "health" in t:
        ok, msg = _status()
        return {"success": ok, "message": msg}

    # "speak with voicebox <text>"
    import re
    m = re.match(r"(?:speak|say)(?: with)? voice ?box\s+(.+)", t)
    if m:
        ok, msg = _speak(m.group(1).strip())
        if not ok and "not reachable" in msg:
            msg += (" Run the Voicebox app (or `python vendor/voicebox/backend/server.py`) "
                    "so Jarvis can use its voices.")
        return {"success": ok, "message": msg}

    # Bare "voicebox" or anything else: report status + setup steps.
    ok, msg = _status()
    if not ok:
        msg += (" To use it, run the Voicebox app or its backend, then try "
                "'voicebox status' or 'speak with voicebox <text>'.")
    return {"success": ok, "message": msg}
