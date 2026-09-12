"""Activity log: in-memory ring buffer (for the GUI/web dashboard) plus a
persistent, rotating on-disk audit log (data/jarvis.log).

The on-disk log is the always-on audit trail for a self-acting agent: it
records every command, action, plugin run, skill install/rollback, and
failure with a timestamp. It never gets truncated away like the in-memory
buffer does.
"""
import datetime
import threading
from pathlib import Path

LOGS = []
LOG_LOCK = threading.Lock()
MAX_LOGS = 250

_LOG_FILE = None          # resolved lazily from config; override via set_log_file()
_DEFAULT_MAX_BYTES = 1_000_000
_BACKUPS = 3
_max_bytes = _DEFAULT_MAX_BYTES


def set_log_file(path):
    """Override the on-disk log path (used by tests). Pass None to disable
    file persistence entirely."""
    global _LOG_FILE
    _LOG_FILE = Path(path) if path else None


def set_max_bytes(n):
    global _max_bytes
    _max_bytes = int(n)


def _resolve_log_file():
    global _LOG_FILE
    if _LOG_FILE is not None:
        return _LOG_FILE
    try:
        import config
        _LOG_FILE = config.DATA_DIR / config.LOG_FILE
    except Exception:
        _LOG_FILE = None
    return _LOG_FILE


def _rotate(path: Path):
    """Roll jarvis.log -> jarvis.log.1 -> ... -> jarvis.log.N (drop oldest)."""
    for i in range(_BACKUPS - 1, 0, -1):
        old = path.with_name(f"{path.name}.{i}")
        new = path.with_name(f"{path.name}.{i + 1}")
        if old.exists():
            if new.exists():
                new.unlink()
            old.replace(new)
    bak = path.with_name(f"{path.name}.1")
    if bak.exists():
        bak.unlink()
    if path.exists():
        path.replace(bak)


def add_log(source: str, message: str):
    timestamp = datetime.datetime.now().strftime("%H:%M:%S")
    full_ts = datetime.datetime.now().isoformat(timespec="seconds")
    entry = {"ts": timestamp, "source": source, "message": str(message)}

    with LOG_LOCK:
        LOGS.append(entry)
        if len(LOGS) > MAX_LOGS:
            LOGS.pop(0)

    path = _resolve_log_file()
    if path is not None:
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            if path.exists() and path.stat().st_size > _max_bytes:
                _rotate(path)
            with open(path, "a", encoding="utf-8") as f:
                f.write(f"[{full_ts}] {source}: {message}\n")
        except Exception:
            pass  # logging must never take the assistant down

    print(f"[{source}] {message}")


def get_logs(limit: int = 100):
    with LOG_LOCK:
        return list(LOGS[-limit:])
