"""Notes skill -- a small, fully offline memory pad.

Say or type:
    "take a note: buy milk"
    "note down the wifi password"
    "read my notes"
    "clear notes"

Notes are appended to data/notes.txt with a timestamp, one per line.
Standard library only -- no network, no shell, no file access outside
the notes file. This is also a worked example of a plugin that keeps
its own state.
"""
import datetime
from pathlib import Path

import config

PLUGIN_NAME = "notes"
TRIGGERS = [
    "take a note",
    "add a note",
    "make a note",
    "write a note",
    "note down",
    "note that",
    "read my notes",
    "read the notes",
    "show my notes",
    "show notes",
    "list notes",
    "clear notes",
    "delete notes",
]

NOTES_FILE = config.DATA_DIR / "notes.txt"

_ADD_MARKERS = ("take a note", "add a note", "make a note", "write a note", "note down", "note that")


def _append(text: str):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    with NOTES_FILE.open("a", encoding="utf-8") as f:
        f.write(f"[{stamp}] {text}\n")


def _read():
    if not NOTES_FILE.exists():
        return []
    return [
        line.rstrip("\n")
        for line in NOTES_FILE.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _take_note(text: str):
    lower = text.lower()
    for marker in _ADD_MARKERS:
        if marker in lower:
            note = text[lower.index(marker) + len(marker):].strip(" :,-")
            if note:
                _append(note)
                return {"success": True, "message": f"Noted: {note}"}
            return {"success": False, "message": "What should I write down?"}
    return {"success": False, "message": "What should I write down?"}


def handle(text, context):
    lower = text.lower().strip()

    if "clear notes" in lower or "delete notes" in lower:
        if NOTES_FILE.exists():
            NOTES_FILE.unlink()
            return {"success": True, "message": "Cleared your notes."}
        return {"success": True, "message": "There are no notes to clear."}

    if any(w in lower for w in ("read", "show", "list")):
        notes = _read()
        if not notes:
            return {"success": True, "message": "You have no notes yet. Say 'take a note' to add one."}
        return {"success": True, "message": "Your notes: " + " | ".join(notes[-10:])}

    return _take_note(text)
