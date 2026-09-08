"""Lightweight local file index for voice-driven file search & opening.
Walks a handful of common user folders, keeps an in-memory name->path
index, and refreshes itself periodically in the background so the
first search isn't stuck waiting on a full disk walk.
"""
import os
import threading
import time
import difflib
from pathlib import Path

from core.logging_utils import add_log

SKIP_DIR_NAMES = {"node_modules", "__pycache__", ".git", "$RECYCLE.BIN"}


class FileIndex:
    def __init__(self, folders=None, refresh_seconds=600):
        home = Path.home()
        self.folders = [home / f for f in (folders or ["Desktop", "Documents", "Downloads", "Pictures"])]
        self.refresh_seconds = refresh_seconds
        self.index = {}  # lowercase filename -> full path
        self.lock = threading.Lock()
        self._build()
        threading.Thread(target=self._refresh_loop, daemon=True).start()

    def _build(self):
        new_index = {}
        for folder in self.folders:
            if not folder.exists():
                continue
            for root, dirs, files in os.walk(folder):
                dirs[:] = [d for d in dirs if d not in SKIP_DIR_NAMES and not d.startswith(".")]
                for name in files:
                    new_index[name.lower()] = str(Path(root) / name)

        with self.lock:
            self.index = new_index
        add_log("files", f"Indexed {len(new_index)} files.")

    def _refresh_loop(self):
        while True:
            time.sleep(self.refresh_seconds)
            try:
                self._build()
            except Exception as e:
                add_log("files", f"Reindex error: {e}")

    def search(self, query: str, limit=5):
        query = query.lower().strip()
        with self.lock:
            items = list(self.index.items())

        exact = [(n, p) for n, p in items if query in n]
        if exact:
            return exact[:limit]

        close_names = difflib.get_close_matches(query, [n for n, _ in items], n=limit, cutoff=0.4)
        by_name = dict(items)
        return [(n, by_name[n]) for n in close_names]
