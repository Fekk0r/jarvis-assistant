# Jarvis Assistant — Code Review & README Audit

Scope: every source file under `main.py`, `config.py`, `core/`, `gui/`,
`web/`, `plugins/`, and `scripts/`, reviewed at commit `0743baf`
(`feature/animated-avatar-face` merge). Findings are grouped by
severity; a summary of what was changed in this branch is at the end.

The overall architecture is clean and the safety posture is unusually
good for a hobby project: a single choke-point for privileged actions
(`ActionExecutor.execute`), review-gated plugin generation, an
always-available lock, and graceful degradation when Ollama / whisper /
the camera / TTS are missing. The issues below are edge cases, not
design problems.

---

## High

### 1. Substring matching in the rule-based parser (fixed)
`core/intent_parser.py` matched keywords with `"word" in raw`, so:

- `"hey"` matched **"they"**, **"whey"**, … → spurious greeting
- `"date"` matched **"update"** → "update chrome" answered with today's date
- `"ram"` matched **"program"**, **"grammar"**, **"frame"** → spurious system stats
- `"mute"` matched **"commute"**, **"permute"** → spurious volume toggle

All keyword matches now use whole-word boundaries (`_has_word` /
`_has_any_word`). Regression-tested in `tests/test_intent_parser.py`.

### 2. Dangerous-action confirmation matched substrings (fixed)
`core/assistant.py` confirmed/cancelled a pending shutdown if the reply
merely *contained* "yes"/"no"/"confirm"/"cancel". So with a shutdown
pending, **"yes, tell me a joke" would confirm it** and **"no problem,
open notepad" would cancel it**. Confirmation now requires the whole
message to be a short yes/no (e.g. `yes`, `yep`, `confirm`, `do it` /
`no`, `cancel`, `stop`, `abort`, `never mind`).

### 3. QThread object could be destroyed while running (fixed)
`gui/main_window.py` overwrote `self._worker` on each send. If a second
message was sent while the first `AssistantWorker` was still running,
the old `QThread` could be garbage-collected, producing the classic
PySide6 "QThread: Destroyed while thread is still running" crash. Now:
sends are ignored while a worker is running, the Send button is
disabled, and the worker is `deleteLater()`-ed on `finished`.

### 4. Missing dependencies crashed before the friendly error handler (fixed)
`main.py` imported `uvicorn`, `fastapi` (via `web.server`), `pyttsx3`
(via `core.speaker`), etc. at module top level — *outside* the
`try/except ImportError` that was meant to catch them. A missing
dependency produced a raw traceback instead of the intended "Run
install.bat" message. Heavy imports are now lazy: missing web deps
disable the dashboard (with a warning) instead of killing the app, and
missing `pyttsx3` disables voice replies instead of killing the app.

### 5. Assistant Lock password stored as unsalted SHA-256 (fixed)
`core/lock_auth.py` stored a bare `sha256(password)` hex digest. Now
uses salted PBKDF2-HMAC-SHA256 (`<salt_hex>$<digest>`, 200k
iterations) with constant-time comparison. Legacy bare-SHA256 files
are still accepted so existing installs aren't locked out, and the
next `set_password()` migrates them. Tests cover both formats.

---

## Medium

### 6. `cmd /c start` fallback used `shell=True` (fixed)
`core/action_executor.py::_do_open_app` fell back to
`subprocess.Popen([...], shell=True)`. The executable comes from the
app allowlist so this was low risk, but `shell=True` is unnecessary
here and invites quoting bugs; it is now `Popen(["cmd", "/c", "start", "", exe])`
with no shell. The `webbrowser.open(str(arg))` / `os.startfile` calls
elsewhere are unchanged.

### 7. `chat_history` list was mutated from multiple threads (fixed)
The voice loop, the GUI worker, and the web dashboard can all call
`handle_text` concurrently, and all append to `self.chat_history`.
Appends/saves are now guarded by a lock.

### 8. Help text disagreed with the parser (fixed)
`_do_help` suggested "snap edge left", which the window regex doesn't
parse (it expects `snap left <target>`). Help now says "snap left edge".

### 9. `_do_window` assumes `arg` is a dict
If the LLM fallback returns `{"intent": "window", "arg": "chrome"}` (a
string, not `{"action": ..., "target": ...}`), `arg["action"]` raises
`TypeError`. It's caught by `execute`'s broad handler so it degrades to
"Action failed", but a targeted message would be friendlier. *Left as
a recommendation.*

### 10. Face model update path in `scripts/enroll_face.py`
`recognizer.update(...)` requires the label to already exist in the
trained model. Re-enrolling the *same* name after changing the sample
set can raise `cv2` errors that aren't caught around the train/update
call. Low impact (setup script), but worth a try/except that falls back
to full retraining from all saved samples.

---

## Low / informational

- **`config.py` `PRIVILEGED_INTENTS`** includes `stats`, `window`,
  `list_windows`, `file_search`, `screenshot` — conservative, arguably
  over-restrictive for read-only actions like `stats`/`list_windows`,
  but erring strict is the right default. `lock`/`assistant_lock` are
  correctly *not* gated (locking should always be possible).
- **`web/server.py`** binds loopback by default, which is right. The
  README's `0.0.0.0` warning is accurate. One nit: the dashboard's
  `poll()` overwrites the command log with the server log every 3s, so
  a just-typed command's response can be visually replaced — cosmetic.
- **`core/file_search.py`** builds an in-memory index on a background
  thread, fine. Duplicate filenames: last one wins; `search` opens the
  first exact hit with no disambiguation. Reasonable for v1.
- **`core/speaker.py`** now handles missing `pyttsx3`, but a *present*
  `pyttsx3` that keeps failing to init (no SAPI voice) will retry
  forever every 2s on its daemon thread. Harmless, but a backoff cap
  would be tidier.
- **`core/llm_reasoner.py`** classification results are fed straight
  into the executor, so the local LLM can nominate any intent — but it
  still passes through the privilege + confirmation gates, which is the
  correct defense-in-depth.
- **`core/face_auth.py`** correctly avoids the numpy `len(faces)` truthiness
  trap and copies frames for the lock-screen preview. `CAP_DSHOW` is
  Windows-only; this is a Windows-first project, fine.

---

## README accuracy audit

Checked the README against the code:

| Claim | Verdict |
|---|---|
| Offline speech via faster-whisper, auto language detect | ✅ `WHISPER_LANGUAGE=None` → auto |
| Local LLM via Ollama; basics work with Ollama off | ✅ parser + executor are independent of Ollama |
| Face-gated privileged actions, password fallback, lock never gated | ✅ matches `PRIVILEGED_INTENTS` + `lock_auth` |
| "learn to …" drafts to `plugins/pending/`, approve/reject to enable | ✅ matches parser + `PluginLoader` |
| `HOST=0.0.0.0` exposes commands with no login | ✅ accurate warning |
| `pip install winsdk` → `core.windows_hello.request_verification()` | ✅ module exists as described |
| Drop a `.py` in `plugins/` to add a skill | ✅ `PluginLoader.load_all` globs `plugins/*.py` |

Small gaps found and fixed in the README while auditing: no mention of
the new notes plugin (added) and no instructions for running the test
suite (added). Everything else in the README checked out.

---

## What changed on this branch

**Fixes / hardening**
- `core/intent_parser.py` — whole-word keyword matching (no more
  "update"→date, "program"→stats, "commute"→mute false positives).
- `core/confirmation.py` + `core/assistant.py` — strict whole-message
  yes/no confirmation for dangerous actions, with the wake word
  stripped so *spoken* confirmations ("jarvis confirm") work the same
  as typed ones; thread-safe chat history.
- `gui/main_window.py` — safe `QThread` lifetime (no concurrent sends,
  `deleteLater` on finish, Send button disabled while busy).
- `main.py` — lazy imports; web dashboard optional; real "missing
  dependency" message works.
- `core/speaker.py` — TTS optional (missing `pyttsx3` no longer kills
  the app).
- `core/action_executor.py` — `shell=True` removed from app-launch
  fallback; help example fixed to "snap left edge".
- `core/lock_auth.py` — salted PBKDF2 password hashing with legacy
  fallback.

**New feature**
- `plugins/notes.py` — "take a note …", "note down …", "read my notes",
  "clear notes"; timestamped notes in `data/notes.txt`.

**Tests**
- `tests/` — 32 dependency-free unit tests covering the parser fixes,
  confirmation matching (incl. wake-word normalization), password
  hashing (incl. legacy), and the notes plugin.
- `.github/workflows/tests.yml` — runs the suite on every push to
  `main` and every pull request (Python 3.10–3.12).

Run them with: `python -m unittest discover -s tests`
