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
# Optional shared secret for the dashboard API. Empty = no token (fine for
# loopback). If you expose HOST=0.0.0.0, SET THIS to a long random value
# and send it as the "X-Jarvis-Token" header (or type it in the dashboard).
DASHBOARD_TOKEN = ""

# Persistent, rotating audit log (data/jarvis.log). This is the always-on
# trail of everything Jarvis did -- recommended to leave enabled.
LOG_FILE = "jarvis.log"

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
# OLLAMA_HOST is where the LLM/embedding/vision APIs live. Default is a
# local, free Ollama install. It can also point at any OpenAI-compatible
# base URL (self-hosted or a free endpoint) -- no paid API keys are ever
# required or hardcoded.
OLLAMA_HOST = "http://localhost:11434"
USE_LLM_FALLBACK = True
OLLAMA_MODEL = "llama3.2"
CHAT_HISTORY_CONTEXT = 20   # recent messages fed to the LLM as context each turn
CHAT_HISTORY_LIMIT = 200    # messages kept in data/chat_history.json across restarts

# --- long-term memory (SQLite, data/jarvis_memory.db) ---
MEMORY_DB = "jarvis_memory.db"
# Semantic (embedding) retrieval, fully local via Ollama. When disabled
# or unreachable, memory falls back to keyword search automatically.
EMBED_ENABLED = True
EMBED_MODEL = "nomic-embed-text"   # ollama pull nomic-embed-text
# Optional local vision model used for screen OCR when Windows OCR
# isn't available: ollama pull llava
OCR_VISION_MODEL = "llava"

# --- autonomy: how far the self-coding pipeline goes without asking ---
# 0 = draft to plugins/pending only (human reviews)
# 1 = + static permission scan (reject undeclared capabilities)
# 2 = + sandbox/smoke-trial in a subprocess
# 3 = + auto-install with rollback on failure
# 4 = + provenance requirements for external origins (full auto)
AUTONOMY_LEVEL = 4
# Permissions each skill origin may auto-use. 'generated' (local LLM)
# is deliberately the strictest: LLM-drafted code must not run shell
# commands or hit the network, because no human or repo reviewed it.
SKILL_ORIGIN_POLICY = {
    "user": {"files", "network", "shell", "screen"},
    "generated": {"files", "screen"},
    "github": {"files", "network", "shell", "screen"},
    "huggingface": {"files", "network", "shell", "screen"},
}

# --- system integration (Windows-first) ---
ENABLE_TRAY = True                 # system-tray icon with a quick menu
PUSH_TO_TALK_ENABLED = False       # hold a hotkey to talk instead of wake word
PUSH_TO_TALK_HOTKEY = "ctrl+alt+j"

# --- proactive & self-evolution (Phase 4) ---
EVOLUTION_ENABLED = True           # watch repeated activity and propose/author skills
PATTERN_THRESHOLD = 5              # repeats before a pattern triggers a suggestion
EVOLUTION_AUTO_INSTALL = True      # author + install skills automatically (through the pipeline)
EVOLUTION_MAX_EPISODE_SAMPLES = 3  # recent episodes used to describe a pattern to the LLM

# --- RAG over local files (fully offline) ---
KNOWLEDGE_FOLDERS = ["Desktop", "Documents", "Downloads"]  # relative to home
KNOWLEDGE_CHUNK_SIZE = 1200
KNOWLEDGE_CHUNK_OVERLAP = 150
RAG_TOP_K = 4

# --- scheduled automations ---
SCHEDULE_POLL_SECONDS = 30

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
    "shutdown", "restart", "open_app", "screenshot", "stats", "read_screen",
    "window", "list_windows", "file_search",
    "generate_plugin", "approve_plugin", "reject_plugin",
    "schedule", "list_schedules", "cancel_schedule",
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
