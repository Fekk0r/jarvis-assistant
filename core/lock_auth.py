"""Password fallback for the Assistant Lock overlay (gui/lock_screen.py).

Kept separate from the GUI module so scripts/set_lock_password.py can
set a password without importing PySide6 at all. Face recognition can
fail -- bad lighting, camera hiccup, whatever -- and you should never
be locked out of your own assistant because of it.
"""
import hashlib

import config

_PASSWORD_FILE = config.DATA_DIR / "lock_password.hash"


def _hash(pw: str) -> str:
    return hashlib.sha256(pw.encode("utf-8")).hexdigest()


def password_is_set() -> bool:
    return _PASSWORD_FILE.exists()


def set_password(pw: str):
    _PASSWORD_FILE.write_text(_hash(pw))


def check_password(pw: str) -> bool:
    if not _PASSWORD_FILE.exists():
        return False
    return _PASSWORD_FILE.read_text().strip() == _hash(pw)
