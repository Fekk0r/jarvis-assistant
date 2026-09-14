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
# OLLAMA_HOST is where the models live. Default is a local, free Ollama
# install. It can also point at any server that speaks the Ollama HTTP
# API (e.g. llama.cpp server, or a self-hosted/free endpoint) -- no paid
# API keys are ever required or hardcoded.
OLLAMA_HOST = "http://localhost:11434"
USE_LLM_FALLBACK = True

# One model per role. Different tasks have very different size/speed
# needs, so the assistant uses a *router* (core/model_router.py) instead
# of one model for everything. See ENGINE.md for per-hardware
# recommendations (including uncensored/abliterated options).
#
#   chat    -- open conversation + grounded answers over your files
#   intent  -- fast command classification (tiny model is ideal)
#   code    -- the self-coding loop (writing new skills)
#   embed   -- semantic memory (embeddings)
#   vision  -- screen OCR fallback
# Defaults below are small and work out-of-the-box ("ollama pull llama3.2").
# For THIS machine (20 GB RAM / 6 GB VRAM / 1 TB Samsung 980 NVMe) the
# strongest recommended chat/code model is Qwen3-30B-A3B *abliterated*
# (30B MoE, ~3B active/token, IQ2/IQ3 GGUF). Import it once and swap in:
#   ollama create qwen3-30b-a3b-abliterated -f Modelfile
#   CHAT_MODEL = "qwen3-30b-a3b-abliterated"
#   CODE_MODEL = "qwen3-30b-a3b-abliterated"
# Exact pull/import steps + faster fallbacks: see ENGINE.md.
CHAT_MODEL = "llama3.2"
INTENT_MODEL = "llama3.2"
CODE_MODEL = "llama3.2"
EMBED_MODEL = "nomic-embed-text"   # ollama pull nomic-embed-text
VISION_MODEL = "llava"             # ollama pull llava

# Backwards-compatible alias: any role left unset falls back to this.
OLLAMA_MODEL = "llama3.2"

# Generation options sent to the model (Ollama "options" field). Smaller
# context = less RAM + faster. Lower temperature = more predictable.
MODEL_OPTIONS = {
    "num_ctx": 4096,
    "temperature": 0.7,
    "top_p": 0.9,
}
# Intent classification must be fast and deterministic.
INTENT_OPTIONS = {"num_ctx": 2048, "temperature": 0.0}
# Keep the model resident in RAM this long (Ollama keep_alive) so replies
# don't pay a reload penalty on every turn.
OLLAMA_KEEP_ALIVE = "30m"

CHAT_HISTORY_CONTEXT = 20   # recent messages fed to the LLM as context each turn
CHAT_HISTORY_LIMIT = 200    # messages kept in data/chat_history.json across restarts

# --- long-term memory (SQLite, data/jarvis_memory.db) ---
MEMORY_DB = "jarvis_memory.db"
# Semantic (embedding) retrieval, fully local via Ollama. When disabled
# or unreachable, memory falls back to keyword search automatically.
EMBED_ENABLED = True

# --- layered memory (TencentDB Agent Memory port, core/tencent_memory.py) ---
# L0 raw conversations -> L1 atomic facts -> L2 scenes -> L3 persona, with
# hybrid keyword+embedding recall (RRF). Distillation runs in the
# background after every TENCENT_L1_EVERY_N conversation turns.
TENCENT_MEMORY_ENABLED = True
TENCENT_L1_EVERY_N = 5

# --- self-coding discipline (Ponytail, core/ponytail.py) ---
# Injects the "lazy senior dev" decision ladder (YAGNI -> reuse -> stdlib
# -> platform -> installed dep -> one line -> minimum) into the code
# generation + self-review prompts, from vendor/ponytail/AGENTS.md.
PONYTAIL_ENABLED = True

# --- autonomy: how far the self-coding pipeline goes without asking ---
# 0 = draft to plugins/pending only (human reviews)
# 1 = + static permission scan (reject undeclared capabilities)
# 2 = + sandbox/smoke-trial in a subprocess
# 3 = + auto-install with rollback on failure
# 4 = + provenance requirements for external origins (full auto)
AUTONOMY_LEVEL = 4
# Full-auto operation never asks for a confirmation prompt. Dangerous actions
# still emit a notification and audit event before execution; set this true
# only if an operator intentionally wants the legacy confirmation flow.
REQUIRE_ACTION_CONFIRMATION = False
# Permissions each skill origin may auto-use. 'generated' (local LLM)
# is deliberately the strictest: LLM-drafted code must not run shell
# commands or hit the network, because no human or repo reviewed it.
# 'web' is user-chosen full trust (the user explicitly wants autonomous
# acquisition); provenance + scan + trial + rollback still apply.
SKILL_ORIGIN_POLICY = {
    "user": {"files", "network", "shell", "screen"},
    "generated": {"files", "screen"},
    "github": {"files", "network", "shell", "screen"},
    "huggingface": {"files", "network", "shell", "screen"},
    "web": {"files", "network", "shell", "screen"},
}

# ECC-inspired self-review: before a non-user skill is installed, a second
# LLM pass reviews it from a fresh context. A failed review blocks install.
SELF_REVIEW_SKILLS = True

# --- web access ("agent reach") ---
# The agent can search the web and read pages to fill gaps in its own
# knowledge. Read-only by default; downloaded *code* always goes through
# the skill pipeline (provenance -> scan -> trial -> install -> rollback).
# Search uses DuckDuckGo's HTML endpoint (free, no API key); fetching a
# page uses Scrapling when installed, else plain requests.
WEB_ENABLED = True
WEB_SEARCH_URL = "https://html.duckduckgo.com/html/"
WEB_MAX_RESULTS = 5
WEB_FETCH_TIMEOUT = 20
# Skill acquisition from the open web (GitHub, Hugging Face, gists, ...).
WEB_SKILL_DOWNLOAD = True
# Which page fetcher to prefer. "auto" tries the strongest available and
# falls back gracefully; "basic" = Scrapling Fetcher/requests; "stealth" =
# Camoufox (anti-bot); "dynamic" = Playwright (JS-heavy pages).
WEB_FETCHER = "auto"  # "auto" | "basic" | "stealth" | "dynamic"
# Jina Reader (from Panniantong/Agent-Reach's web channel): read any URL
# as Markdown with zero keys. Tried in the "auto" ladder.
WEB_JINA_ENABLED = True

# Firecrawl (self-hosted crawl API, vendored firecrawl-py SDK). Off unless
# you run the Firecrawl server; when enabled it's tried after Crawl4AI.
FIRECRAWL_ENABLED = False
FIRECRAWL_API_URL = "http://localhost:3002"
FIRECRAWL_API_KEY = "fc-local"

# Voicebox (jamiepine/voicebox, vendored): local AI voice studio / TTS.
# The plugin talks to a running Voicebox backend (FastAPI).
VOICEBOX_URL = "http://localhost:8000"

# --- OpenSpace skill-management layer (optional, local-first) ---
# The vendored OpenSpace package is available for local SKILL.md discovery
# and an optional MCP runtime. Jarvis never starts its server automatically.
OPENSPACE_ENABLED = True
OPENSPACE_CLOUD_MODE = "off"
OPENSPACE_MAX_RESULTS = 5
OPENSPACE_MCP_TIMEOUT_SECONDS = 600

# --- OpenWolf local project-memory reference ---
# Jarvis only searches the vendored docs/status. It never runs npm/pnpm,
# starts the OpenWolf daemon, installs hooks, or connects remotely.
OPENWOLF_ENABLED = True
OPENWOLF_RUNTIME_ENABLED = False
ARCHITECTURE_SOURCES_DIR = "architecture"

# --- ten-layer local agent architecture ---
# These are capability flags, not cloud-provider switches. All defaults point
# to local files/processes and no paid API key is accepted or required.
AGENT_STACK_ENABLED = True
AGENT_STRATEGY_FILE = "agent_strategy.json"
AGENT_DESIGN_FILE = "agent_design.json"
AGENT_FEEDBACK_FILE = "agent_feedback.json"
AGENT_OBSERVABILITY_FILE = "agent_events.jsonl"
AGENT_LOCAL_ONLY = True

# --- unified agent ecosystem (all local/reference integrations) ---
# Reef and Codebase Memory MCP are never contacted automatically. Orca and
# OpenMontage remain local reference/skill layers; Agency Agents is a local
# persona catalog. No cloud or paid API is enabled by these defaults.
AGENT_ECOSYSTEM_ENABLED = True
REEF_ENABLED = False
CODEBASE_MEMORY_ENABLED = True
CODEBASE_MEMORY_COMMAND = "codebase-memory-mcp"
ORCA_ENABLED = True
AGENCY_AGENTS_ENABLED = True
OPENMONTAGE_ENABLED = True

# --- agent reach (autonomous web grounding) ---
# When enabled, an open question that no built-in command handles is
# researched live (search + fetch) before/alongside the local LLM, so
# the assistant reaches the web ON ITS OWN -- no "look up" needed. The
# question text goes to DuckDuckGo, same as an explicit web search.
AGENT_REACH_ENABLED = True
AGENT_REACH_MAX_RESULTS = 3
AGENT_REACH_MAX_PAGES = 2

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
    "fetch_skill", "ingest_url",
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
