"""Self-diagnostics: a "doctor" check that reports what's installed and
working, to smooth the first-run friction the README warns about.

Everything here is non-destructive and degrades gracefully -- a missing
piece is reported as absent, never as a crash.
"""
import platform
import shutil
import sys

import config


def _importable(modname: str) -> bool:
    try:
        __import__(modname)
        return True
    except Exception:
        return False


def ollama_status(host=None, timeout=5):
    """Check whether Ollama (or an OpenAI-compatible host) is reachable
    and list its models. Returns {'reachable': bool, 'models': [...]}."""
    host = (host or config.OLLAMA_HOST or "http://localhost:11434").rstrip("/")
    try:
        import requests
        resp = requests.get(f"{host}/api/tags", timeout=timeout)
        resp.raise_for_status()
        data = resp.json()
        models = [m.get("name", "") for m in data.get("models", [])]
        return {"reachable": True, "models": models}
    except Exception:
        return {"reachable": False, "models": []}


def run_diagnostics():
    """Return a dict of checks. Add to this as capabilities grow."""
    checks = {}

    checks["python"] = platform.python_version()
    checks["os"] = platform.system()

    checks["ffmpeg"] = bool(shutil.which("ffmpeg"))
    checks["git"] = bool(shutil.which("git"))

    checks["packages"] = {
        "psutil": _importable("psutil"),
        "pyautogui": _importable("pyautogui"),
        "speech_recognition": _importable("speech_recognition"),
        "pyaudio": _importable("pyaudio"),
        "faster_whisper": _importable("faster_whisper"),
        "cv2": _importable("cv2"),
        "pyttsx3": _importable("pyttsx3"),
        "win32gui": _importable("win32gui"),
        "requests": _importable("requests"),
        "keyboard": _importable("keyboard"),
        "pypdf": _importable("pypdf"),
        "docx": _importable("docx"),
        "websocket": _importable("websocket"),
    }

    checks["face_model"] = (config.DATA_DIR / "face_model.yml").exists()
    checks["password_set"] = (config.DATA_DIR / "lock_password.hash").exists()

    ollama = ollama_status()
    checks["ollama"] = ollama
    from core.model_router import model_for
    checks["chat_model"] = model_for("chat")
    checks["intent_model"] = model_for("intent")
    checks["code_model"] = model_for("code")
    checks["embed_model"] = model_for("embed")
    checks["vision_model"] = model_for("vision")
    checks["chat_model_present"] = checks["chat_model"] in ollama["models"]
    checks["embed_model_present"] = checks["embed_model"] in ollama["models"]

    return checks


def summarize(checks: dict) -> str:
    """Turn a diagnostics dict into a short, spoken/typed-friendly report."""
    lines = []

    pkgs = checks.get("packages", {})
    missing = sorted(k for k, v in pkgs.items() if not v)
    if missing:
        lines.append("missing packages: " + ", ".join(missing))
    else:
        lines.append("all core packages present")

    if not checks.get("ffmpeg"):
        lines.append("ffmpeg is NOT installed (media skills need it)")
    else:
        lines.append("ffmpeg: ok")

    ollama = checks.get("ollama", {})
    if not ollama.get("reachable"):
        lines.append("Ollama is not reachable -- chat/embeddings/vision will degrade")
    else:
        lines.append(f"Ollama reachable ({len(ollama.get('models', []))} models)")
        if not checks.get("chat_model_present"):
            lines.append(f"chat model '{checks.get('chat_model', '?')}' not pulled yet")
        if not checks.get("embed_model_present"):
            lines.append(f"embedding model '{checks.get('embed_model', '?')}' not pulled yet")

    if not checks.get("face_model"):
        lines.append("no face model -- run scripts/enroll_face.py")
    if not checks.get("password_set"):
        lines.append("no fallback password -- run scripts/set_lock_password.py")

    return " | ".join(lines) if lines else "All checks passed."
