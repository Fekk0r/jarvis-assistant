"""Check-your-mail skill via IMAP -- standard library only, no extra deps.

Uses an app password (never your main password), stored in
data/mail.json:
    {"imap_host": "imap.gmail.com", "port": 993,
     "username": "you@gmail.com", "password": "<app password>",
     "mailbox": "INBOX"}

Say or type: "check my mail", "read my email", "how many emails".

Read-only (no sending). The connection goes directly from your machine
to your mail server -- no third party sees your credentials, and the
password is never logged.
"""
import json
from email.header import decode_header
from pathlib import Path

import config

PERMISSIONS = ["network"]
PLUGIN_NAME = "mail"
TRIGGERS = [
    "check my mail", "check my email", "check email", "check mail",
    "read my email", "read email", "read my mail",
    "how many emails", "any new email", "do i have mail",
]

CONFIG_FILE = config.DATA_DIR / "mail.json"


def load_config(path=None):
    path = Path(path) if path else CONFIG_FILE
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def decode_subject(raw):
    """Decode an RFC 2047 encoded-word subject into plain text."""
    if raw is None:
        return "(no subject)"
    try:
        parts = decode_header(str(raw))
    except Exception:
        return str(raw)
    out = []
    for data, enc in parts:
        if isinstance(data, bytes):
            try:
                out.append(data.decode(enc or "utf-8", errors="replace"))
            except Exception:
                out.append(data.decode("utf-8", errors="replace"))
        else:
            out.append(str(data))
    return " ".join(out).strip() or "(no subject)"


def format_summary(messages):
    if not messages:
        return "No unread mail."
    lines = [f"{m.get('from') or '?'}: {m.get('subject') or '(no subject)'}" for m in messages]
    return f"You have {len(messages)} unread: " + " | ".join(lines)


def fetch_unread(cfg, limit=5):
    """Connect via IMAP and return up to `limit` unread messages as
    [{'from', 'subject', 'date'}]. Raises on connection/auth errors."""
    import imaplib
    mail = imaplib.IMAP4_SSL(str(cfg["imap_host"]), int(cfg.get("port", 993)))
    try:
        mail.login(str(cfg["username"]), str(cfg["password"]))
        mailbox = str(cfg.get("mailbox", "INBOX"))
        mail.select(mailbox)

        typ, data = mail.search(None, "UNSEEN")
        if typ != "OK":
            raise RuntimeError("IMAP search failed")
        ids = data[0].split() if data and data[0] else []

        messages = []
        for num in ids[-limit:]:
            typ, msg_data = mail.fetch(num, "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE)])")
            if typ != "OK" or not msg_data or msg_data[0] is None:
                continue
            raw = msg_data[0][1]
            if isinstance(raw, bytes):
                raw = raw.decode("utf-8", "replace")
            entry = {"from": "", "subject": "", "date": ""}
            for line in raw.splitlines():
                low = line.lower()
                if low.startswith("from:"):
                    entry["from"] = line[5:].strip()
                elif low.startswith("subject:"):
                    entry["subject"] = decode_subject(line[8:].strip())
                elif low.startswith("date:"):
                    entry["date"] = line[5:].strip()
            messages.append(entry)
        return messages
    finally:
        try:
            mail.logout()
        except Exception:
            pass


def handle(text, context):
    cfg = load_config()
    if cfg is None:
        return {"success": False, "message":
                "No mail account configured. Create data/mail.json with "
                "imap_host, username, and password (use an app password)."}
    if not all(k in cfg for k in ("imap_host", "username", "password")):
        return {"success": False, "message": "data/mail.json needs imap_host, username, and password."}
    try:
        messages = fetch_unread(cfg)
    except Exception as e:
        return {"success": False, "message": f"Couldn't check mail: {e}"}
    return {"success": True, "message": format_summary(messages)}
