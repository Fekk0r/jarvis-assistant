"""Central configuration. Tweak these values to change Jarvis's behavior
without touching the rest of the codebase."""
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
PLUGINS_DIR = BASE_DIR / "plugins"
ASSETS_DIR = BASE_DIR / "assets"

DATA_DIR.mkdir(exist_ok=True)
PLUGINS_DIR.mkdir(exist_ok=True)


def get_face_cascade_path() -> str:
    """Path to the Haar cascade used for face detection. Some
    opencv-contrib-python builds don't ship the cv2/data cascade files,
    so fall back to our own bundled copy in assets/ when that happens."""
    import cv2

    bundled = Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
    if bundled.is_file():
        return str(bundled)
    return str(ASSETS_DIR / "haarcascade_frontalface_default.xml")


# Web dashboard. 127.0.0.1 means only THIS PC can reach it. If you change
# HOST to "0.0.0.0" to reach it from your phone, understand that this
# exposes system commands (shutdown, open_app, ...) to your whole local
# network with no login -- only do that on a network you trust.
HOST = "127.0.0.1"
PORT = 8000

WAKE_WORD = "jarvis"
ALWAYS_ON_MIC = False  # if True, every heard phrase is treated as a command,
                        # not just ones that start with the wake word

# --- face auth (webcam + OpenCV, see core/face_auth.py) ---
FACE_CONFIDENCE = 70.0  # LBPH distance -- LOWER is a stricter match.
                         # If it doesn't recognize you, try 80 or 90.
AUTH_TIMEOUT = 25.0      # seconds the last recognized face stays "trusted"

# --- offline speech-to-text (faster-whisper) ---
WHISPER_MODEL_SIZE = "base"  # tiny / base / small / medium -- bigger = more accurate, slower
WHISPER_LANGUAGE = None       # None = auto-detect (good for mixed Arabic/French/English);
                               # or force a code like "en", "fr", "ar" for speed/accuracy

# --- local LLM (Ollama, http://localhost:11434) ---
USE_LLM_FALLBACK = True
OLLAMA_MODEL = "llama3.2"
CHAT_HISTORY_CONTEXT = 20   # recent messages fed to the LLM as context each turn
CHAT_HISTORY_LIMIT = 200    # messages kept in data/chat_history.json across restarts

# --- file search ---
FILE_INDEX_REFRESH_SECONDS = 600
FILE_SEARCH_FOLDERS = ["Desktop", "Documents", "Downloads", "Pictures"]

# --- known desktop apps (extend via data/apps.json, same keys, lowercase) ---
APPS = {
    "notepad": "notepad.exe",
    "calculator": "calc.exe",
    "chrome": "chrome.exe",
    "edge": "msedge.exe",
    "explorer": "explorer.exe",
    "file explorer": "explorer.exe",
    "cmd": "cmd.exe",
    "terminal": "wt.exe",
    "paint": "mspaint.exe",
    "settings": "ms-settings:",
    "control panel": "control.exe",
    "task manager": "taskmgr.exe",
    "word": "winword.exe",
    "excel": "excel.exe",
    "powerpoint": "powerpnt.exe",
}

# Actions that require a currently-recognized face before they'll run.
# Note: "lock" and "assistant_lock" are deliberately NOT in this set --
# locking only ever restricts what Jarvis will do, so anyone should be
# able to trigger it; only unlocking and system/state-changing actions
# need the face check.
PRIVILEGED_INTENTS = {
    "shutdown", "restart", "open_app", "screenshot", "stats",
    "window", "list_windows", "file_search",
    "generate_plugin", "approve_plugin", "reject_plugin",
}
DANGEROUS_INTENTS = {"shutdown", "restart"}


def load_custom_apps() -> dict:
    path = DATA_DIR / "apps.json"
    if not path.exists():
        return {}
    try:
        return {str(k).lower(): v for k, v in json.loads(path.read_text()).items()}
    except Exception:
        return {}
