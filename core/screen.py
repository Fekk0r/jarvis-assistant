"""Screen capture + local OCR, used by the 'read my screen' intent.

Fully local and free. Capture uses pyautogui (already a dependency).
OCR tries, in order:

1. Windows.Media.Ocr via the optional `winsdk` package -- built into
   Windows, no model download, best zero-cost option on Windows.
2. A local vision model via Ollama (the 'vision' role in config, e.g.
   `ollama pull llava`) -- portable fallback.

Everything degrades gracefully: if none of these are available,
capture_and_ocr() returns None and the caller reports it politely.
"""
import base64
import io

from core.logging_utils import add_log

try:
    import pyautogui
except ImportError:
    pyautogui = None

try:
    import requests
except ImportError:
    requests = None


def capture():
    """Return a PIL Image of the primary screen, or None if unavailable."""
    if pyautogui is None:
        add_log("screen", "pyautogui not installed; screen capture unavailable.")
        return None
    try:
        return pyautogui.screenshot()
    except Exception as e:
        add_log("screen", f"capture failed: {e}")
        return None


def _ocr_windows(image) -> str:
    """Best-effort Windows OCR via winsdk. Untested (written without a
    Windows machine); returns '' on any failure so callers fall back."""
    try:
        import asyncio
        from winsdk.windows.media.ocr import OcrEngine
        from winsdk.windows.globalization import Language
        from winsdk.windows.storage.streams import InMemoryRandomAccessStream, DataWriter
        from winsdk.windows.graphics.imaging import BitmapDecoder
    except ImportError:
        return ""

    async def _run():
        buf = io.BytesIO()
        image.save(buf, format="PNG")
        data = buf.getvalue()

        stream = InMemoryRandomAccessStream()
        writer = DataWriter(stream.get_output_stream_at(0))
        writer.write_bytes(data)
        await writer.store_async()
        await writer.flush_async()

        decoder = await BitmapDecoder.create_async(stream)
        bitmap = await decoder.get_software_bitmap_async()

        engine = OcrEngine.try_create_from_language(Language("en-US"))
        if engine is None:
            engine = OcrEngine.try_create_from_user_profile_languages()
        if engine is None:
            return ""

        result = await engine.recognize_async(bitmap)
        return result.text

    try:
        return asyncio.run(_run()).strip()
    except Exception as e:
        add_log("screen", f"Windows OCR failed: {e}")
        return ""


def _ocr_ollama(image) -> str:
    """OCR via a local Ollama vision model. Returns '' if unavailable."""
    if requests is None:
        return ""
    from core.model_router import base_url, keep_alive, model_for, options_for
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    try:
        resp = requests.post(
            base_url() + "/api/generate",
            json={
                "model": model_for("vision"),
                "prompt": "Read all the visible text on this screen image. "
                          "Return only the text, nothing else.",
                "images": [b64],
                "stream": False,
                "keep_alive": keep_alive(),
                "options": options_for("vision"),
            },
            timeout=60,
        )
        resp.raise_for_status()
        return (resp.json().get("response") or "").strip()
    except Exception as e:
        add_log("screen", f"Ollama vision OCR failed: {e}")
        return ""


def ocr(image) -> str:
    """Extract text from a PIL Image using the first available local OCR."""
    text = _ocr_windows(image)
    if text:
        return text
    return _ocr_ollama(image)


def capture_and_ocr() -> str:
    """Capture the screen and read its text, or return None if it can't."""
    image = capture()
    if image is None:
        return None
    text = ocr(image)
    return text or None
