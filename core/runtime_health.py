"""Windows-local runtime health checks with no network side effects."""
from __future__ import annotations

import os
import platform
import shutil
from pathlib import Path
from typing import Any

from core.model_policy import is_local_endpoint


def snapshot(data_dir: str | Path, model_endpoint: str = "http://localhost:11434") -> dict[str, Any]:
    data_dir = Path(data_dir)
    checks: dict[str, Any] = {
        "os": platform.system(),
        "python": platform.python_version(),
        "windows_target": platform.system() == "Windows",
        "data_dir": str(data_dir),
        "data_dir_exists": data_dir.is_dir(),
        "data_dir_writable": False,
        "ffmpeg": bool(shutil.which("ffmpeg")),
        "git": bool(shutil.which("git")),
        "ollama_endpoint": model_endpoint,
        "ollama_is_local": is_local_endpoint(model_endpoint),
        "pid": os.getpid(),
    }
    try:
        data_dir.mkdir(parents=True, exist_ok=True)
        probe = data_dir / ".health-probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        checks["data_dir_writable"] = True
    except OSError:
        pass
    checks["healthy"] = bool(checks["data_dir_writable"] and checks["ollama_is_local"])
    return checks


def format_report(checks: dict[str, Any]) -> str:
    state = "healthy" if checks.get("healthy") else "needs attention"
    return (
        f"Jarvis {state}; OS={checks.get('os')}; Python={checks.get('python')}; "
        f"data writable={checks.get('data_dir_writable')}; "
        f"Ollama local={checks.get('ollama_is_local')}; ffmpeg={checks.get('ffmpeg')}"
    )
