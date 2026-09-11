"""Password fallback for the Assistant Lock overlay (gui/lock_screen.py).

Kept separate from the GUI module so scripts/set_lock_password.py can
set a password without importing PySide6 at all. Face recognition can
fail -- bad lighting, camera hiccup, whatever -- and you should never
be locked out of your own assistant because of it.

Passwords are stored as a salted PBKDF2-HMAC-SHA256 hash (format:
"<salt_hex>$<digest>"). Older versions stored a bare, unsalted SHA-256
hex digest; those are still accepted by check_password() so upgrading
doesn't lock anyone out, and the next set_password() migrates them to
the stronger format.
"""
import hashlib
import hmac
import secrets

import config

_PASSWORD_FILE = config.DATA_DIR / "lock_password.hash"

_ITERATIONS = 200_000
_LEGACY_DIGEST_LEN = 64  # bare sha256 hexdigest written by older versions


def _hash_legacy(pw: str) -> str:
    return hashlib.sha256(pw.encode("utf-8")).hexdigest()


def _hash(pw: str, salt: bytes) -> str:
    return hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), salt, _ITERATIONS).hex()


def password_is_set() -> bool:
    return _PASSWORD_FILE.exists()


def set_password(pw: str):
    salt = secrets.token_bytes(16)
    _PASSWORD_FILE.write_text(f"{salt.hex()}${_hash(pw, salt)}")


def check_password(pw: str) -> bool:
    if not _PASSWORD_FILE.exists():
        return False
    stored = _PASSWORD_FILE.read_text().strip()

    if "$" in stored:
        salt_hex, digest = stored.split("$", 1)
        try:
            salt = bytes.fromhex(salt_hex)
        except ValueError:
            return False
        return hmac.compare_digest(_hash(pw, salt), digest)

    # Legacy format: bare sha256 hexdigest from an older version.
    return hmac.compare_digest(_hash_legacy(pw), stored)
