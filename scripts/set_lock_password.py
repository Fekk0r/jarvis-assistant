"""Sets (or resets) the fallback password for the Assistant Lock
screen. Run this once, right after enrolling your face:

    python scripts/set_lock_password.py
"""
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.lock_auth import set_password

if __name__ == "__main__":
    pw = getpass.getpass("Set a fallback password for the Assistant Lock screen: ")
    confirm = getpass.getpass("Confirm: ")

    if pw != confirm:
        print("Passwords didn't match, nothing was saved.")
    elif not pw:
        print("Password can't be empty, nothing was saved.")
    else:
        set_password(pw)
        print("Saved. You can use this password to unlock the Assistant Lock screen.")
