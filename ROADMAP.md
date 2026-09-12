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
| 2 | Sandbox trial | + run the skill in an isolated, dry-run jail with timeouts |
| 3 | Auto-install + rollback | + install, monitor, auto-revert on first failure |
| 4 | Full auto *(target)* | + provenance check, permission manifest, audit log, silent notification |

The **only hard line**: executable code never comes from free-text web
search results. It comes from (a) the local LLM (through the pipeline
above), (b) pinned open-source sources, or (c) the user. Reading the web
for *knowledge* is always allowed; executing code found by search is
not.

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

- **Phase 1 — backbone:** memory layer, skill registry + provenance,
  sandbox + auto-rollback, permission manifest. *(in progress — memory
  layer built)*
- **Phase 2 — system integration:** system tray, global hotkey/push-to-
  talk, screen capture + local OCR/vision, OS backend abstraction
  (Windows first).
- **Phase 3 — capabilities as skills:** mail summary, timers/reminders,
  ffmpeg clip editing, OBS control, YouTube upload — ideally several
  written *by the agent itself* as the proof of the loop.
- **Phase 4 — proactive:** semantic memory, RAG over local files,
  scheduled automations, self-optimization.

## Decisions (fixed for now)

- **Windows-only** this phase; a portability layer (OS backend
  interface) is planned but later.
- **Offline-first default.** Network integrations are opt-in plugins
  that declare `PERMISSIONS = ["network", ...]`.
- **Full system access** is the goal, but every action lands in an
  always-on audit log (for debugging and trust, not gating).
