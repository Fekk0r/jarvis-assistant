"""Upload a video to YouTube -- free (YouTube Data API has a free tier),
using your own OAuth app credentials.

Setup (one-time):
  1. Create a free OAuth "Desktop/limited-input" client at
     https://console.cloud.google.com -> APIs & Services -> Credentials.
  2. Enable the YouTube Data API v3.
  3. Put the credentials in data/youtube.json:
       {"client_id": "...", "client_secret": "..."}

Say or type:
    "upload <file> to youtube"
    "upload <file> to youtube with title <title>"

The first upload starts Google's device-code flow: Jarvis tells you a
URL + code to visit once in your browser. The refresh token is cached in
data/youtube_token.json so later uploads need no interaction.

Declares network+files+shell: uploads are gated behind face auth like
other system-powerful skills.
"""
import json
import re
import time
from pathlib import Path

import config

PERMISSIONS = ["network", "files", "shell"]
PLUGIN_NAME = "youtube"
TRIGGERS = [
    "upload to youtube", "upload video to youtube", "upload to yt",
    "youtube upload", "continue upload", "continue youtube upload",
]

CONFIG_FILE = config.DATA_DIR / "youtube.json"
TOKEN_FILE = config.DATA_DIR / "youtube_token.json"
FLOW_FILE = config.DATA_DIR / "youtube_flow.json"

OAUTH_SCOPE = "https://www.googleapis.com/auth/youtube.upload"
DEVICE_CODE_URL = "https://oauth2.googleapis.com/device/code"
TOKEN_URL = "https://oauth2.googleapis.com/token"
UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos"

CHUNK = 256 * 1024


# ------------------------------------------------------------ pure parsing
def parse_upload(text: str):
    """Parse an upload command into (file_query, title, description).

    Raises ValueError when there's no recognizable file target."""
    t = text.strip()

    # Strip leading verb (case-insensitive; preserves the rest's case).
    t = re.sub(r"(?i)^(?:upload video|upload)\s+", "", t)

    # Extract an optional title/titled clause first (it comes last).
    title = None
    m = re.search(r"(?i)\bwith title\s+(.+)", t)
    if m:
        title = m.group(1).strip().strip('"\'')
        t = t[: m.start()].strip()
    m = re.search(r"(?i)\btitled\s+(.+)", t)
    if m:
        title = m.group(1).strip().strip('"\'')
        t = t[: m.start()].strip()

    # Strip the trailing destination.
    t = re.sub(r"(?i)\s*to\s+youtube$", "", t)
    t = re.sub(r"(?i)\s*to\s+yt$", "", t)

    file_query = t.strip(" ,:.")
    if not file_query:
        raise ValueError("Which file? Say 'upload <file> to youtube'.")
    return file_query, title


def load_config(path=None):
    path = Path(path) if path else CONFIG_FILE
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def load_token(path=None):
    path = Path(path) if path else TOKEN_FILE
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def save_token(token: dict, path=None):
    path = Path(path) if path else TOKEN_FILE
    path.write_text(json.dumps(token), encoding="utf-8")


def save_flow(flow: dict, path=None):
    path = Path(path) if path else FLOW_FILE
    path.write_text(json.dumps(flow), encoding="utf-8")


def load_flow(path=None):
    path = Path(path) if path else FLOW_FILE
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def clear_flow(path=None):
    path = Path(path) if path else FLOW_FILE
    if path.exists():
        path.unlink()


# ------------------------------------------------------------ OAuth (device flow)
def _post_json(url, data, timeout=30):
    import requests
    return requests.post(url, data=data, timeout=timeout)


def start_device_flow(cfg):
    """Begin Google device flow; returns {user_code, verification_url,
    device_code, interval}. Raises on error."""
    import requests
    resp = requests.post(DEVICE_CODE_URL, data={
        "client_id": cfg["client_id"],
        "scope": OAUTH_SCOPE,
    }, timeout=30)
    resp.raise_for_status()
    return resp.json()


def poll_for_token(cfg, device, timeout_seconds=180):
    """Poll Google until the user authorizes. Returns a token dict
    (with refresh_token) or None on timeout/denial."""
    import requests
    deadline = time.time() + timeout_seconds
    interval = int(device.get("interval", 5))
    while time.time() < deadline:
        resp = requests.post(TOKEN_URL, data={
            "client_id": cfg["client_id"],
            "client_secret": cfg.get("client_secret", ""),
            "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
            "device_code": device["device_code"],
        }, timeout=30)
        data = resp.json()
        if "access_token" in data:
            return data
        if data.get("error") in ("access_denied", "expired_token"):
            return None
        time.sleep(interval)
    return None


def refresh_access_token(cfg, token):
    """Get a fresh access token from a refresh token. Returns updated
    token dict or None."""
    import requests
    try:
        resp = requests.post(TOKEN_URL, data={
            "client_id": cfg["client_id"],
            "client_secret": cfg.get("client_secret", ""),
            "grant_type": "refresh_token",
            "refresh_token": token.get("refresh_token", ""),
        }, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        token["access_token"] = data["access_token"]
        if "expires_in" in data:
            token["expires_at"] = time.time() + int(data["expires_in"]) - 60
        return token
    except Exception:
        return None


# ------------------------------------------------------------ upload
def resumable_upload(cfg, token, video_path, title, description="", privacy="unlisted"):
    """Upload a video using the resumable protocol. Returns the video id."""
    import requests

    def access_token():
        if token.get("expires_at", 0) <= time.time():
            refreshed = refresh_access_token(cfg, token)
            if refreshed is None:
                raise RuntimeError("Could not refresh the YouTube token.")
            save_token(refreshed)
        return token["access_token"]

    headers = {"Authorization": f"Bearer {access_token()}",
               "Content-Type": "application/json"}
    metadata = {
        "snippet": {
            "title": title,
            "description": description,
            "categoryId": "22",  # People & Blogs
        },
        "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False},
    }
    resp = requests.post(
        f"{UPLOAD_URL}?uploadType=resumable&part=snippet,status",
        headers=headers, data=json.dumps(metadata), timeout=30)
    resp.raise_for_status()
    location = resp.headers["Location"]

    size = video_path.stat().st_size
    with video_path.open("rb") as f:
        sent = 0
        while sent < size:
            end = min(sent + CHUNK, size)
            payload = f.read(end - sent)
            rng = f"bytes {sent}-{end - 1}/{size}"
            put_headers = {
                "Authorization": f"Bearer {access_token()}",
                "Content-Type": "video/*",
                "Content-Length": str(len(payload)),
                "Content-Range": rng,
            }
            put = requests.put(location, headers=put_headers, data=payload, timeout=120)
            if put.status_code in (200, 201):
                return put.json().get("id")
            if put.status_code not in (308,):
                put.raise_for_status()
            sent = end
    return None


def find_video(query, folders=None):
    """Locate the newest video file matching `query` in common folders
    (or the provided list, used by tests)."""
    import os
    exts = {".mp4", ".mkv", ".mov", ".avi", ".webm", ".flv", ".m4v"}
    if folders is None:
        home = Path.home()
        folders = [home / f for f in ("Videos", "Downloads", "Desktop", "Documents")]
    q = query.lower()
    best, best_mtime = None, 0
    for folder in folders:
        if not folder.exists():
            continue
        for root, _dirs, files in os.walk(folder):
            for name in files:
                p = Path(root) / name
                if p.suffix.lower() in exts and q in name.lower():
                    try:
                        mt = p.stat().st_mtime
                    except OSError:
                        continue
                    if mt > best_mtime:
                        best, best_mtime = p, mt
    return best


def handle(text, context):
    cfg = load_config()
    if cfg is None:
        return {"success": False, "message":
                "YouTube isn't configured. Create data/youtube.json with "
                "client_id and client_secret (free Google OAuth app)."}

    try:
        import requests
    except ImportError:
        return {"success": False, "message": "pip install requests to upload to YouTube."}

    token = load_token()
    low = text.lower()

    # Second step of the device flow: the user said "continue upload".
    if "continue" in low:
        flow = load_flow()
        if flow is None:
            return {"success": False, "message":
                    "No pending YouTube sign-in. Say 'upload <file> to youtube' to start."}
        try:
            device = flow["device"]
            token = poll_for_token(cfg, device, timeout_seconds=120)
        except Exception as e:
            clear_flow()
            return {"success": False, "message": f"Google sign-in failed: {e}"}
        if token is None:
            return {"success": False, "message":
                    f"Not authorized yet. Go to {device['verification_url']} "
                    f"and enter code {device['user_code']}, then say 'continue upload'."}
        save_token(token)
        clear_flow()
        file_query, title = flow["file_query"], flow["title"]
    else:
        try:
            file_query, title = parse_upload(text)
        except ValueError as e:
            return {"success": False, "message": str(e)}

    src = find_video(file_query)
    if src is None:
        return {"success": False, "message": f"No video found matching '{file_query}'."}
    title = title or src.stem

    # First step: start the device flow and tell the user the code now.
    if token is None:
        if load_flow() is not None:
            return {"success": False, "message":
                    "A YouTube sign-in is already waiting. Say 'continue upload' once you've entered the code."}
        try:
            device = start_device_flow(cfg)
        except Exception as e:
            return {"success": False, "message": f"Couldn't start Google sign-in: {e}"}
        save_flow({"device": device, "file_query": file_query, "title": title})
        return {"success": False, "message":
                f"Go to {device['verification_url']} and enter code {device['user_code']}, "
                f"then say 'continue upload'."}

    try:
        video_id = resumable_upload(cfg, token, src, title)
    except Exception as e:
        return {"success": False, "message": f"Upload failed: {e}"}

    if not video_id:
        return {"success": False, "message": "Upload finished but no video id came back."}
    return {"success": True, "message": f"Uploaded '{title}' -- https://youtu.be/{video_id}"}
