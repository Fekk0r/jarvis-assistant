"""OPTIONAL, not wired in by default -- see README.md "Optional: real
Windows Hello" section before using this.

An earlier planning session for this project suggested Windows Hello
for the login/authentication piece. This module is that path: it uses
the `winsdk` package (a Python projection of the Windows Runtime) to
trigger a genuine OS-level Windows Hello prompt -- face, fingerprint,
or PIN, whatever you've configured under Windows Settings > Accounts >
Sign-in options -- instead of the custom webcam+OpenCV recognizer in
face_auth.py.

This is a real, TPM-backed OS security check, which is a meaningfully
stronger guarantee than face_auth.py's LBPH classifier. The tradeoffs:
  - Windows Hello FACE specifically requires an IR-capable camera, not
    a regular RGB webcam -- most laptops/webcams don't have one, in
    which case Windows will offer fingerprint/PIN instead, or nothing.
  - It's an interactive prompt (a small native dialog), not a silent
    background check, so it doesn't fit face_auth.py's "who's currently
    in front of the camera" polling model -- it's better suited to
    gating a single action ("are you sure this is you, right now?").
  - This was written without a Windows machine to verify it against,
    so treat it as a starting point to test and adjust, not a
    guaranteed-working feature.

Install with: pip install winsdk
"""
import asyncio

from core.logging_utils import add_log

try:
    from winsdk.windows.security.credentials.ui import (
        UserConsentVerifier,
        UserConsentVerifierAvailability,
        UserConsentVerificationResult,
    )
    _IMPORT_OK = True
except ImportError:
    _IMPORT_OK = False


async def _is_available_async() -> bool:
    if not _IMPORT_OK:
        return False
    try:
        result = await UserConsentVerifier.check_availability_async()
        return result == UserConsentVerifierAvailability.AVAILABLE
    except Exception as e:
        add_log("hello", f"Windows Hello availability check failed: {e}")
        return False


async def _request_verification_async(message: str) -> bool:
    if not _IMPORT_OK:
        return False
    try:
        result = await UserConsentVerifier.request_verification_async(message)
        return result == UserConsentVerificationResult.VERIFIED
    except Exception as e:
        add_log("hello", f"Windows Hello verification failed: {e}")
        return False


def is_available() -> bool:
    """Blocking convenience wrapper. Returns False (never raises) if
    winsdk isn't installed or Windows Hello isn't set up on this PC."""
    if not _IMPORT_OK:
        return False
    return asyncio.run(_is_available_async())


def request_verification(message="Jarvis needs to verify it's you") -> bool:
    """Blocking convenience wrapper that pops the native Windows Hello
    prompt and waits for the result. Returns False on any failure."""
    if not _IMPORT_OK:
        return False
    return asyncio.run(_request_verification_async(message))
