# Jarvis Assistant

A local, offline-first Windows desktop assistant: an animated on-screen
orb you can talk to or type to, offline speech recognition, a local
LLM for open-ended reasoning, window management, file search, a
face-gated "Assistant Lock", and a plugin system you (or the assistant
itself, with your approval) can extend.

This grew out of the existing FastAPI-based prototype (speech + face
auth + system control) -- that core logic is still in here, now split
across modules and wired into a proper GUI instead of one big script.

## Before you rely on this, please read

- **The Assistant Lock is not a Windows sign-in replacement.** It locks
  *Jarvis* (stops it acting on voice/text until your face is recognized
  again, or you type your fallback password). Your real Windows account
  password / Windows Hello are still your actual security boundary --
  Win+L still works exactly as before, untouched.
- **Face recognition here uses OpenCV's LBPH method** -- lightweight
  and fully offline, good for a convenient personal gate, not
  bank-vault security. Lighting and camera quality matter. A password
  fallback is included so you're never locked out. See "Optional: real
  Windows Hello" below for a stronger alternative if your hardware
  supports it.
- **This was built and reviewed without a Windows PC, microphone, or
  camera available in the environment that wrote it.** The code
  follows the documented, correct APIs for everything it uses, but
  expect some first-run friction (a missing DLL, a camera index that
  isn't 0, a mic driver quirk) -- normal for a project this size that
  I couldn't test end-to-end myself.
- **"Self-evolving" plugins are review-gated, on purpose.** When you
  ask Jarvis to learn a new skill, the local LLM drafts a plugin file,
  but it always lands in `plugins/pending/` -- nothing runs until you
  read it and approve it. Generated code would otherwise run with the
  same access as the rest of the assistant: your PC. *(At autonomy level
  4 the pipeline instead auto-scans, self-reviews with a fresh LLM
  context, trials, installs, and rolls back on failure — no prompts,
  per the user's explicit choice; the technical gates remain.)*

## Features

- Animated desktop orb (PySide6) that changes color/motion for idle,
  listening, thinking, and speaking states
- Fully offline speech-to-text via faster-whisper (no cloud calls for
  voice; auto-detects language by default, so it isn't locked to English)
- Local LLM reasoning + open-ended chat via Ollama, with the fast
  rule-based parser handling core commands first -- basics still work
  even with Ollama off
- Window management: minimize / maximize / close / focus / snap
  left-right, by window title
- Local file search & open, across Desktop/Documents/Downloads/Pictures
- Face-gated privileged actions (opening apps, screenshots, window control,
  file search, plugin generation) with a password fallback; dangerous system
  actions run autonomously at level 4, notify, and write an audit event --
  locking itself is never gated, so it's always available
- Runs at Windows startup (optional, via a Startup-folder shortcut --
  no admin rights, no registry edits)
- Plugin system: drop a `.py` file in `plugins/` to add a new skill
- Self-coding pipeline: "learn to `<describe the skill>`" drafts, scans,
  sandbox-trials, installs, and auto-rolls-back new skills with no
  approval prompts (see `AUTONOMY_LEVEL` in `config.py`)
- Long-term memory: "remember the wifi password is hunter2", "what is
  the wifi password", "what did we do" -- SQLite facts/episodes/
  preferences with local semantic search (Ollama `nomic-embed-text`)
- Layered memory (TencentDB Agent Memory, ported): conversations are
  distilled into atomic facts → recurring scenes → a user persona, and
  recalled hybrid-style (keyword + embedding, RRF) before answering
- Minimal-code discipline (Ponytail): the self-coding loop is injected
  with the "lazy senior dev" decision ladder so it writes the least code
  that works, not bloat
- Ten-layer free/local agent architecture: strategy, agent design, local
  models, SQLite/vector memory, plugins, DAG orchestration, guardrails,
  JSONL observability, Windows deployment, and local feedback are mapped in
  `AGENT_STACK.md` and exposed through `agent architecture`
- Unified agent ecosystem: Reef shared memory, Agency Agents specialist
  personas, Codebase Memory MCP code graph, Orca parallel-agent ADE guidance,
  and OpenMontage video-production pipelines are cloned under `vendor/` and
  searchable together with `agent ecosystem status` / `search agent skills
  for <topic>`. Remote MCP targets are opt-in; no paid keys are configured.
- Timers & reminders: "remind me to call mom in 10 minutes", "set a
  timer for 5 minutes", "list reminders", "cancel reminder ..."
  (persisted in the memory DB; speaks when they come due)
- Open-source skills & models from GitHub / Hugging Face, pinned by
  provenance (origin + ref + sha256) in the skill registry
- Web reach ("agent reach"): "look up `<thing>`" / "fetch `<url>`"
  searches and reads the web (Scrapling → Camoufox stealth → Playwright
  → plain requests, free, no keys). Open questions are **researched
  automatically** — ask anything current and Jarvis searches + fetches +
  answers from live sources on its own (toggle `AGENT_REACH_ENABLED`).
  "fetch skill `<url>`" / "find me a skill for `<thing>`" downloads a raw
  code file and runs it through the full pipeline (scan → fresh-context
  self-review → trial → install → rollback); downloaded code never
  executes straight off the wire
- "ingest `<url>`" turns a page/site into searchable Markdown for the RAG
  layer (Crawl4AI when installed, plain fetch otherwise)
- Browser agent: "use the browser to `<task>`" drives a real browser via
  browser-use + your local LLM to complete multi-step web tasks (needs
  `pip install browser-use` + `playwright install chromium`)
- Powerful skills (anything using files/shell/network/screen) require
  face auth before they run -- same gate as the built-in system actions
- Screen reading: "what's on my screen" (local OCR -- Windows OCR, or
  a local vision model via Ollama `llava` as fallback)
- System tray icon (show/mute/lock/quit) and optional push-to-talk
  hotkey (`ctrl+alt+j`, see `PUSH_TO_TALK_ENABLED`)
- Built-in notes skill: say "take a note: buy milk" / "read my notes" /
  "clear notes" (stored in `data/notes.txt`)
- Media skill: "cut clip `<name>` from 00:10 to 00:30" (local ffmpeg)
- Mail skill: "check my mail" (IMAP app password, read-only, stdlib)
- OBS skill: "start streaming" / "switch scene to `<name>`" (local
  obs-websocket)
- YouTube skill: "upload `<file>` to youtube" (free YouTube Data API with
  your own OAuth app; device-code sign-in, token cached)
- Ask your own files (RAG): "search my files for `<topic>`" / "what does
  my `<file>` say about `<thing>`" (local embeddings + local LLM)
- Scheduled automations: "every weekday at 8am open my calendar" /
  "every 30 minutes check my mail" / "list schedules"
- Self-evolution: repeated activity is detected and (with the LLM) a new
  skill is authored, trialed, and installed automatically; "analyze my
  activity" / "any suggestions" to inspect
- Persistent audit log (`data/jarvis.log`, rotating) records everything
  the assistant did -- the trust trail for a self-acting agent
- Self-diagnostics: say "run diagnostics" / "self check" for a report of
  what's installed, what's missing, and what to fix
- Optional local web dashboard at http://127.0.0.1:8000 (add an optional
  shared token via `DASHBOARD_TOKEN` if you expose it beyond loopback)
- Everything stays on your machine -- no telemetry, no cloud accounts

## Quick start

1. Extract this folder anywhere, e.g. `C:\Jarvis`.
2. Double-click **install.bat** (or run it from a terminal). It creates
   a virtual environment and installs dependencies.
3. Enroll your face:
   ```
   .venv\Scripts\python scripts\enroll_face.py "Your Name"
   ```
4. Set a fallback password:
   ```
   .venv\Scripts\python scripts\set_lock_password.py
   ```
5. Install [Ollama](https://ollama.com/download) and pull a model:
   ```
   ollama pull llama3.2
   ```
   Jarvis works without this step -- you just lose open-ended chat and
   fuzzy command understanding, not the built-in commands or plugins.

   Optional extras, all local and free:
   ```
   ollama pull nomic-embed-text   # semantic memory ("remember ...")
   ollama pull llava              # screen reading fallback OCR
   ```
6. Run it:
   ```
   .venv\Scripts\python main.py
   ```

install.bat also offers to add Jarvis to Windows startup.

## Configuration

Everything tunable lives in `config.py`: the wake word, face-match
confidence threshold, which Whisper model size to load, which Ollama
model to use (one per role — see `ENGINE.md` for hardware sizing and
uncensored model recommendations), which actions require face auth, how
often the file index refreshes, and your custom app shortcuts (also
editable at runtime via `data/apps.json`, same format as the `APPS`
dict).

`HOST` defaults to `127.0.0.1` (this PC only) for the web dashboard.
Changing it to `0.0.0.0` exposes the dashboard -- including
shutdown/restart/app-launch commands -- to your whole local network
with no login. Only do that on a network you trust.

## Adding a plugin

Create `plugins/my_skill.py`:

```python
PLUGIN_NAME = "my_skill"
TRIGGERS = ["do the thing"]  # substrings that activate it

def handle(text, context):
    return {"success": True, "message": "Done!"}
```

Restart Jarvis and it's picked up automatically. Or say "learn to
`<describe the skill>`" and Jarvis will draft one for you to review in
`plugins/pending/` -- say "approve plugin `<name>`" once you're happy
with it, or "reject plugin `<name>`" to discard it.

## Optional: real Windows Hello

`core/windows_hello.py` is an unwired-in bonus module that calls the
real OS-level Windows Hello prompt (face/fingerprint/PIN, whatever
you've set up under Windows Settings > Sign-in options) via the
`winsdk` package, instead of the custom webcam recognizer. It's a
genuinely stronger, TPM-backed check -- but Windows Hello Face
specifically needs an IR camera (most webcams don't have one), it's an
interactive prompt rather than a silent background check, and it was
written without a Windows machine to verify it against. If you want to
try it: `pip install winsdk`, then call
`core.windows_hello.request_verification()` wherever you'd like a
stronger check (e.g. in place of `self.face.get_user()` for one
specific privileged action).

## Project layout

```
main.py              entry point (GUI + web dashboard + assistant)
config.py              all the settings in one place
core/                   backend: speech, face auth, LLM, intents, plugins
gui/                     PySide6 windows: main orb window, lock screen
plugins/                 your skills live here (+ pending/ for drafts)
scripts/                  one-off setup scripts (enroll face, set password)
vendor/                    third-party code injected from GitHub (Scrapling,
                           TencentDB Agent Memory, Ponytail, OpenSpace,
                           Reef, Agency Agents, Codebase Memory MCP, Orca,
                           OpenMontage, OpenWolf, and 79 architecture
                           source snapshots (see `vendor/ARCHITECTURE_SOURCES.md`))
web/                       optional FastAPI dashboard
data/                       created at runtime -- face model, logs, screenshots
```

## Tests

A dependency-free test suite (304 tests) covers the command parser, the
skill pipeline (scan/trial/install/rollback + self-review), memory,
automations, RAG, the model router, web search parsing, the web plugin,
and skill acquisition:

```
.venv\Scripts\python -m unittest discover -s tests
```

## Troubleshooting

- **First, say "run diagnostics"** (or "self check"). It reports which
  packages/models/tools are missing and what to do -- the fastest way to
  find out what's wrong on a fresh machine.
- **PyAudio fails to install**: it needs a prebuilt wheel for your
  Python version; if pip can't find one, try
  `pip install pipwin && pipwin install pyaudio`.
- **"Face model not found"**: run `scripts\enroll_face.py` first.
- **Startup shortcut / COM errors**: run
  `.venv\Scripts\python Scripts\pywin32_postinstall.py -install` once,
  or just skip auto-startup and launch manually.
- **No LLM replies**: make sure the Ollama app/service is running and
  you've pulled the model named in `config.py` (`OLLAMA_MODEL`).
- **Camera opens slowly or not at all**: if you have more than one
  camera, try index 1 or 2 instead of 0 in the `cv2.VideoCapture(...)`
  calls in `core/face_auth.py` and `scripts/enroll_face.py`.
- **A command isn't recognized**: the fast parser (`core/intent_parser.py`)
  only understands fairly literal phrasing by design; anything it
  misses falls through to the local LLM if Ollama is running. Without
  Ollama, stick to the phrasings in `core/intent_parser.py` or add a
  plugin.
