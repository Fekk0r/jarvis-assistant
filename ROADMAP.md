# Jarvis Assistant — Roadmap

## Vision

A **self-evolving, fully-integrated Windows personal assistant**: an
always-on agent that can do "basically anything" on the machine — run
apps, manage files, read the screen, help with daily life and creative
workflows (streaming, editing, uploading) — and that **teaches itself
new skills** by writing or acquiring code, with **zero human prompts** in
the loop.

The user never approves a skill, never confirms an action. The agent
acts, notifies, and keeps an always-on audit trail. Safety comes from
*technical* controls (provenance, hashing, sandboxing, testing,
rollback), not from interrupting the human.

## Autonomy model — controls instead of prompts

The agent never asks permission. Instead, every skill flows through an
automated pipeline. Levels of maturity for that pipeline:

| L | Name | What happens automatically |
|---|------|----------------------------|
| 0 | Draft only *(today)* | LLM writes a plugin to `plugins/pending/`, human reads it |
| 1 | Draft + verify | + static scan (AST: `subprocess`, file/network access), auto-generated unit tests must pass |
| 2 | Smoke trial | + run the skill once in a subprocess (temp cwd, hard timeout, smoke assertions). A *trial*, not an OS sandbox |
| 3 | Auto-install + rollback | + install, monitor, auto-revert on first failure |
| 4 | Full auto *(target)* | + provenance check, permission manifest, audit log, silent notification |

The **only hard line**: executable code never comes from free-text web
search results. It comes from (a) the local LLM (through the pipeline
above), (b) pinned open-source sources, or (c) the user. Reading the web
for *knowledge* is always allowed; executing code found by search is
not.

The always-on **audit log** (`data/jarvis.log`, rotating) records every
action so a self-acting agent can be inspected after the fact -- this is
for trust and debugging, not a gate.

## Open-source sources & provenance

**GitHub — a primary skill source.** The agent browses the GitHub search
API (filtering by stars, author, license, recency), reads and evaluates
candidates, then pins provenance before use: repo → commit SHA → file
hash, preferring signed/verified authors. Every acquired skill records
its origin in the skill registry.

**Hugging Face — a primary *model* source** (embeddings, vision/OCR,
speech), not code. Rules: `safetensors` over pickle (pickle executes
arbitrary code on load), pin model revision + sha256, and any runnable
artifact goes through the same sandbox as code.

**Local LLM generation — the default path** for new skills. The agent
writes its own code for a new capability, which then flows through
scan → sandbox → test → install → rollback.

**User plugins —** drop-in `.py` files, as today.

The **skill registry** (a table in the memory DB) records, for every
skill: `origin`, `source`, `ref` (commit/revision), `sha256`,
`permissions`, `status`, test results, and rollback history. This
registry is the trust boundary that makes full autonomy safe.

## Memory & self-evolution

**Storage — SQLite** (`data/jarvis_memory.db`), stdlib `sqlite3`, WAL
mode so the voice loop, GUI worker, and web dashboard can read/write
concurrently:

- `facts` — key → value ("wifi password" → "..."), with source,
  confidence, last-accessed.
- `episodes` — timestamped events ("uploaded VOD, 2h14m"), the raw
  material for pattern detection.
- `preferences` — learned settings ("always record 1080p").
- `skills` — the registry above.

**Retrieval — two layers:**

1. Exact + substring + close-match (difflib) keyword search — fast path,
   built first.
2. Semantic search via local embeddings (Ollama `nomic-embed-text`) —
   next layer, no schema change needed.

**Self-evolution loop:**

1. Episodic memory surfaces a pattern ("asked to trim silence 6× this
   month").
2. Agent drafts a skill → provenance → sandbox → self-test → install.
3. Outcomes feed back into memory → better future skills.

## Capabilities roadmap (Windows-first)

- **Phase 1 — backbone: DONE.** `core/memory.py` (SQLite facts/episodes/
  preferences/reminders + skill registry), `core/skill_manager.py` (scan
  → trial → install → rollback pipeline honoring `AUTONOMY_LEVEL` 0–4),
  permission manifest in `core/plugin_loader.py`, and
  `core/embeddings.py` + semantic search over memory.
- **Phase 2 — system integration: mostly done.** `gui/tray.py` (system
  tray), `core/hotkey.py` (push-to-talk), `core/screen.py` (capture +
  local OCR). Remaining: OS backend abstraction (Windows first) and
  multi-monitor/window-targeted capture.
- **Phase 3 — capabilities as skills: DONE.** `core/reminders.py`
  (timers/reminders + natural-language time parsing), `plugins/media.py`
  (ffmpeg clip extraction), `plugins/mail.py` (IMAP unread summary,
  stdlib), `plugins/obs_control.py` (obs-websocket), `plugins/youtube.py`
  (device-flow OAuth + resumable upload via the free YouTube Data API).
- **Phase 4 — proactive: DONE (first pass).** `core/knowledge.py` (RAG
  over local files: text/pdf/docx, chunking, semantic + keyword
  retrieval), `core/automation.py` (recurring schedules that fire stored
  intents), `core/evolution.py` (episode pattern detection → suggestions
  → LLM-authored skills through the pipeline, fully automatic).
- **Phase 5 — agent reach (web): DONE (first pass).** `core/web.py`
  (search via DuckDuckGo HTML; page fetch through a fetcher ladder —
  Scrapling `Fetcher` → `StealthyFetcher`/Camoufox → `DynamicFetcher`/
  Playwright → plain `requests` — plus a Crawl4AI `crawl()`; all free),
  `core/agent_reach.py` (the **autonomous** loop: an open question is
  searched + fetched + answered from live sources on its own — the
  "reach", not just "access"), `plugins/web.py` ("look up / fetch"),
  `plugins/browser_agent.py` (browser-use: operate a real browser to
  complete multi-step web tasks), the **`fetch_skill`** intent (download
  a raw code file from a pinned URL or search → full pipeline), and the
  **`ingest_url`** intent (Crawl4AI → Markdown → chunks → RAG corpus).
  Downloaded code never executes straight off the wire; read-only pages
  are fetched into context, and only `ingest`/`fetch_skill` ever store
  anything.

## Built so far (this branch)

| Module | What it does |
|---|---|
| `core/memory.py` | SQLite memory: facts, episodes, preferences, skill registry; keyword + semantic search |
| `core/embeddings.py` | local embeddings via Ollama (any OpenAI-compatible host), cosine similarity |
| `core/skill_manager.py` | autonomy pipeline: AST scan → subprocess trial → install → rollback; provenance + origin policy |
| `core/plugin_loader.py` | permission manifest (`PERMISSIONS = [...]`) exposed to the manager |
| `core/confirmation.py` | wake-word-aware legacy confirm/cancel matching; disabled by default at full autonomy because dangerous actions notify and audit instead of prompting |
| `gui/tray.py` | programmatic-orb tray icon: show/mute/lock/quit |
| `core/hotkey.py` | push-to-talk global hotkey (`keyboard`) |
| `core/screen.py` | screen capture + OCR (Windows OCR → Ollama vision fallback) |
| `core/reminders.py` | timers/reminders scheduler + natural-language time parser |
| `plugins/media.py` | ffmpeg clip extraction (local, declares files+shell) |
| `plugins/mail.py` | IMAP unread-mail summary (stdlib, read-only) |
| `plugins/obs_control.py` | OBS scene/stream/record control via obs-websocket |
| `plugins/youtube.py` | YouTube upload (device-flow OAuth + resumable upload) |
| `core/knowledge.py` | RAG over local files (txt/md/pdf/docx, chunking, embeddings) |
| `core/automation.py` | recurring schedules (daily/weekly/interval) that fire intents |
| `core/evolution.py` | episode pattern detection → suggestions → auto-authored skills |
| `core/web.py` | web search (DuckDuckGo HTML) + tiered page fetch (Scrapling/Camoufox/Playwright/requests) + Crawl4AI `crawl()`, free |
| `core/agent_reach.py` | autonomous search → fetch → grounded answer (the "reach" loop) |
| `plugins/web.py` | "look up / fetch" chat skill — read-only web perception |
| `plugins/browser_agent.py` | browser-use: operate a real browser to complete multi-step web tasks |
| `core/skill_manager.py` +`review_plugin` | ECC-style fresh-context self-review gate before a non-user skill runs |
| `fetch_skill` intent | download a skill from a pinned URL/search → scan → review → trial → install |
| `ingest_url` intent | Crawl4AI → Markdown → chunks → RAG corpus |
| `core/tencent_memory.py` | TencentDB Agent Memory port: L0→L3 layered memory + hybrid RRF recall |
| `core/ponytail.py` | Ponytail "lazy senior dev" minimalism injected into the self-coding loop |
| `core/vendor.py` | vendored GitHub source (Scrapling/TencentDB/ponytail) on `sys.path` |

Powerful plugins (files/shell/network/screen) are face-gated at runtime,
mirroring the privileged built-in intents.

## Known gaps (honest status)

What is *not* yet done or proven -- so nobody mistakes this for finished:

- **Not exercised on Windows yet.** Tray, hotkey, screen OCR, face auth,
  mic/whisper, window control, shutdown, and the startup shortcut are
  written to documented APIs but have never run on a real Windows
  machine. First-run friction is expected; `run diagnostics` is the
  fastest way to triage it.
- **Skill "trial" is not an OS sandbox.** It is subprocess isolation +
  timeout + temp cwd. Real OS-level isolation (Windows Sandbox /
  restricted token) is the documented next hardening step.
- **LLM-authored skills may use `files`.** The generated-code origin
  policy allows `files`/`screen` (no shell/network). That is broad for
  un-reviewed code; tighten per your risk appetite.
- **Web dashboard trust boundary.** Loopback is safe; exposing
  `HOST=0.0.0.0` extends trust to the LAN and combines with the ~25s
  face-auth timeout. Use `DASHBOARD_TOKEN` if you expose it.
- **Scheduled automations are pre-authorized at creation time** and fire
  without a per-fire face check (dangerous intents are never auto-fired).
- **English-only intents** even though Whisper transcribes many languages.
- **No OS-level multi-user / profiles** and no packaging (exe) yet.
- **Coverage**: orchestration, the web server, and all hardware/Windows
  paths are not unit-tested (they need the real machine).

All of it is local-and-free by default (`config.OLLAMA_HOST`), with no
paid API keys anywhere; every network-capable piece degrades gracefully
to an offline fallback.

## Injected from GitHub (vendored under `vendor/`)

The GitHub integrations are cloned (shallow) into `vendor/` and integrated natively or as reference/skill layers —
the actual source is committed, not just referenced by pip/npm name:

| Repo | License | How it's injected |
|---|---|---|
| `D4Vinci/Scrapling` | BSD-3 | `core/vendor.py` puts `vendor/Scrapling` on `sys.path`; `core/web.py` imports Scrapling from the vendored copy as a fallback to pip (`Fetcher` / `StealthyFetcher`/Camoufox / `DynamicFetcher`/Playwright). |
| `TencentCloud/TencentDB-Agent-Memory` | MIT | `core/tencent_memory.py` is a **native Python port** of its L0→L3 layered memory + hybrid (keyword+embedding, RRF) recall, running on our SQLite + Ollama — no Node/Docker. The original TS engine stays in `vendor/` as the reference. |
| `DietrichGebert/ponytail` | MIT | `core/ponytail.py` loads `vendor/ponytail/AGENTS.md` verbatim and injects the "lazy senior dev" decision ladder into `generate_plugin` + the self-review prompt. |
| `Panniantong/Agent-Reach` | MIT | `core/agent_reach_gateway.py` bridges it: its "web" channel mechanism (Jina Reader → Markdown) is ported into `core/web.py::_fetch_jina` and used in the fetch ladder; `doctor()` runs Agent-Reach's own diagnostics for the 13+ platform channels. |
| `firecrawl/firecrawl` (+ `firecrawl-py` SDK) | MIT | `core/web.py::_fetch_firecrawl` scrapes via the self-hosted Firecrawl server using the vendored SDK, tried in `crawl()` after Crawl4AI (`FIRECRAWL_ENABLED`). |
| `jamiepine/voicebox` | MIT | `plugins/voicebox.py` talks to a running Voicebox backend (FastAPI, vendored `backend/`) for local AI TTS / cloned voices — "voicebox status" / "speak with voicebox …". |
| `modelstudioai/openwork` | MIT | vendored as **reference only** (`LICENSE`/`README`/`AGENTS.md`): it's a standalone TypeScript/Electron desktop agent app, not code our Python stack can import. |
| `HKUDS/OpenSpace` | MIT | vendored at `vendor/OpenSpace` (commit `38277815ed44a53d757973c2bc4454c3b6426698`); `core/openspace_gateway.py` provides local `SKILL.md` search and health checks without requiring OpenSpace's optional runtime. The upstream MCP/skill-evolution layer remains available for explicit Python 3.12+ setup; cloud mode is off by default. |
| `diepzee/reef` | AGPL-3.0-or-later | vendored shared-memory MCP source at `vendor/reef`; `core/agent_ecosystem.py` records the remote target but never connects without explicit auth/config. |
| `msitarzewski/agency-agents` | MIT | vendored specialist Markdown personas at `vendor/agency-agents`; unified local search surfaces relevant roles without executing persona files. |
| `DeusData/codebase-memory-mcp` | MIT | vendored local code-graph source at `vendor/codebase-memory-mcp`; explicit `codebase-memory-mcp` stdio target is reported when the Windows binary is installed. Generated grammar/embedding payloads are excluded from the repository snapshot. |
| `stablyai/orca` | MIT | vendored skills and orchestration references at `vendor/orca`; desktop UI/runtime remains an optional standalone Windows app, not imported into Jarvis. |
| `calesthio/OpenMontage` | AGPL-3.0-or-later | vendored pipeline manifests, tools, schemas, and agent skills at `vendor/OpenMontage`; local FFmpeg/Piper/Remotion paths remain optional and no provider keys are configured. |

## Ten-layer free/local architecture

See [`AGENT_STACK.md`](AGENT_STACK.md). The image is treated as a capability checklist, not a shopping list: paid/hosted logos are deliberately not dependencies. The new local modules provide strategy JSON, role/workflow definitions, SQLite vectors, a local model policy, a dependency-aware runner, guardrails, JSONL metrics, Windows health scripts, feedback suggestions, and a safe OpenWolf project-memory reference for the genuine gaps. `vendor/ARCHITECTURE_SOURCES.md` records 79 lightweight GitHub source snapshots from the image checklist; proprietary apps, Forgejo's non-GitHub upstream, paid-provider keys, model weights, node_modules, and runtime startup are explicitly excluded.

## ECC — what we adopted, what we didn't

[ECC](https://github.com/affaan-m/ECC) (agent-harness performance
system: skills, instincts, memory, security, research-first dev) was
evaluated. It is 800+ skills + rulesets written for *other* coding-agent
harnesses (Claude Code / Codex / Opencode / Cursor), so vendoring it
wholesale would drag in a foreign plugin format and a huge surface area.

Instead, its **concepts** are already the shape of this codebase, so we
adopt them natively:

| ECC concept | Where it lives here |
|---|---|
| Plan before build | `ROADMAP.md` + per-phase design before code |
| Verify changes with tests | `python -m unittest discover -s tests` — run on every change |
| Self-review from a fresh context | `llm_reasoner.review_plugin` gate in `SkillManager` (`SELF_REVIEW_SKILLS`) |
| Remember what matters | SQLite memory (`core/memory.py`) + audit log (`core/logging_utils.py`) |
| Turn wins into reusable skills | `core/evolution.py` → `SkillManager` pipeline |

## Decisions (fixed for now)

- **Windows-only** this phase; a portability layer (OS backend
  interface) is planned but later.
- **Hardware pinned**: 20 GB RAM / 6 GB VRAM / 1 TB Samsung 980 NVMe —
  model recommendations in `ENGINE.md` target this machine.
- **Web reach is read-only by default** (search + fetch). Acquired *code*
  goes through the same pipeline as LLM-authored code; the origin policy
  treats `web` as full-trust (user's explicit choice) but provenance,
  scan, self-review, trial, and rollback still all apply.
- **Agent reach grounds open questions automatically** (`AGENT_REACH_ENABLED`,
  default on): a question that isn't a built-in command is searched +
  fetched live. This sends the question text to DuckDuckGo, exactly like
  an explicit web search — turn it off in `config.py` if you want
  strictly offline chat.
- **Offline-first default.** Network integrations are opt-in plugins
  that declare `PERMISSIONS = ["network", ...]`.
- **Full system access** is the goal, but every action lands in an
  always-on audit log (for debugging and trust, not gating).
- **Scheduled automations** are authorized at *creation* time (the
  `schedule` intent is face-gated); firing is then pre-authorized. The
  `DANGEROUS_INTENTS` (shutdown/restart) are never auto-fired.
