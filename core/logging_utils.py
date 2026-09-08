"""Simple in-memory activity log, shared by the GUI, the web dashboard,
and every backend module. Kept intentionally dumb (a capped list behind
a lock) -- this is for on-screen visibility, not an audit trail."""
import threading
import datetime

LOGS = []
LOG_LOCK = threading.Lock()
MAX_LOGS = 250


def add_log(source: str, message: str):
    timestamp = datetime.datetime.now().strftime("%H:%M:%S")
    entry = {"ts": timestamp, "source": source, "message": str(message)}

    with LOG_LOCK:
        LOGS.append(entry)
        if len(LOGS) > MAX_LOGS:
            LOGS.pop(0)

    print(f"[{source}] {message}")


def get_logs(limit: int = 100):
    with LOG_LOCK:
        return list(LOGS[-limit:])
