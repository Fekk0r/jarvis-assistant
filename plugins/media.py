"""Media skills -- local ffmpeg clip extraction.

Say or type:
    "cut clip <name> from 00:10 to 00:30"
    "make a clip from 00:10 to 00:30 of <name>"
    "trim the first 30 seconds of <name>"

Requires ffmpeg on PATH (https://ffmpeg.org). The clip is written next
to the source as `<name>_clip_<start>_<end>.<ext>` using a fast stream
copy. Everything runs locally -- no network, no uploads.

This plugin demonstrates a skill that legitimately needs `files` +
`shell`, declared below so the skill manager / executor can gate it
behind face auth.
"""
import shutil
import subprocess
from pathlib import Path

PERMISSIONS = ["files", "shell"]
PLUGIN_NAME = "media"
TRIGGERS = [
    "cut clip", "cut the video", "cut video",
    "trim video", "trim the video",
    "make a clip", "extract clip", "clip the video",
]

VIDEO_EXT = {".mp4", ".mkv", ".mov", ".avi", ".webm", ".flv", ".m4v"}
VIDEO_FOLDERS = ["Videos", "Downloads", "Desktop"]


def parse_time(token: str) -> int:
    """'HH:MM:SS' | 'MM:SS' | 'SS' -> seconds."""
    parts = [int(p) for p in str(token).strip().split(":") if p != ""]
    if not parts:
        raise ValueError(f"bad time '{token}'")
    if len(parts) == 3:
        h, m, s = parts
    elif len(parts) == 2:
        h, m, s = 0, parts[0], parts[1]
    elif len(parts) == 1:
        h, m, s = 0, 0, parts[0]
    else:
        raise ValueError(f"bad time '{token}'")
    if not (0 <= m <= 59 and 0 <= s <= 59):
        raise ValueError(f"bad time '{token}'")
    return h * 3600 + m * 60 + s


def build_trim_command(source, start_sec, end_sec, output):
    """ffmpeg argv for a lossless-ish clip via stream copy."""
    return [
        "ffmpeg", "-y",
        "-i", str(source),
        "-ss", str(start_sec),
        "-to", str(end_sec),
        "-c", "copy",
        str(output),
    ]


_TRIGGER_PREFIXES = (
    "cut clip", "cut the video", "cut video", "cut a clip",
    "trim video", "trim the video",
    "make a clip", "extract clip", "clip the video",
)


def parse_clip(text: str):
    """Parse a clip request into (file_query, start_sec, end_sec).

    Raises ValueError with a friendly message when unparseable."""
    import re
    t = text.lower().strip()

    # Strip the trigger phrase itself so the filename query is clean.
    for prefix in _TRIGGER_PREFIXES:
        if t.startswith(prefix):
            t = t[len(prefix):].strip(" ,:")
            break

    m = re.search(r"first\s+(\d+)\s*seconds?\s+of\s+(.+)", t)
    if m:
        return m.group(2).strip(), 0, int(m.group(1))

    m = re.search(r"from\s+(\d{1,2}(?::\d{2}){0,2})\s+to\s+(\d{1,2}(?::\d{2}){0,2})\s+of\s+(.+)", t)
    if m:
        return m.group(3).strip(), parse_time(m.group(1)), parse_time(m.group(2))

    m = re.search(r"(.+?)\s+from\s+(\d{1,2}(?::\d{2}){0,2})\s+to\s+(\d{1,2}(?::\d{2}){0,2})", t)
    if m:
        return m.group(1).strip(), parse_time(m.group(2)), parse_time(m.group(3))

    raise ValueError("Say something like 'cut clip vacation from 00:10 to 00:30'.")


def find_video(query: str, folders=None, home=None):
    """Return the most recently modified video whose filename contains
    `query`, searching the given folders (defaults to Videos/Downloads/
    Desktop under the user's home)."""
    import os
    home = Path(home) if home else Path.home()
    folders = folders or [home / f for f in VIDEO_FOLDERS]
    q = query.lower()
    best = None
    best_mtime = 0
    for folder in folders:
        if not folder.exists():
            continue
        for root, _dirs, files in os.walk(folder):
            for name in files:
                p = Path(root) / name
                if p.suffix.lower() in VIDEO_EXT and q in name.lower():
                    try:
                        mt = p.stat().st_mtime
                    except OSError:
                        continue
                    if mt > best_mtime:
                        best, best_mtime = p, mt
    return best


def handle(text, context):
    try:
        query, start, end = parse_clip(text)
    except ValueError as e:
        return {"success": False, "message": str(e)}

    if end <= start:
        return {"success": False, "message": "End time must be after start time."}

    src = find_video(query)
    if src is None:
        return {"success": False, "message": f"No video found matching '{query}'."}
    if shutil.which("ffmpeg") is None:
        return {"success": False, "message": "ffmpeg isn't installed -- get it at https://ffmpeg.org"}

    out = src.with_name(f"{src.stem}_clip_{start}_{end}{src.suffix}")
    try:
        subprocess.run(build_trim_command(src, start, end, out),
                       check=True, capture_output=True, timeout=600)
    except subprocess.CalledProcessError as e:
        tail = (e.stderr or b"").decode("utf-8", "replace")[-200:]
        return {"success": False, "message": f"ffmpeg failed: {tail}"}
    except subprocess.TimeoutExpired:
        return {"success": False, "message": "ffmpeg timed out."}

    return {"success": True, "message": f"Saved clip to {out.name}."}
