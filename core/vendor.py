"""Path helpers for third-party code vendored under vendor/ (injected
from GitHub). Lets the assistant use a vendored copy as a fallback when
the equivalent pip/npm package isn't installed, so the "agent reach"
tools work even on a machine that hasn't run pip install.

Vendored here:
  vendor/Scrapling/            github.com/D4Vinci/Scrapling        (BSD-3)
  vendor/TencentDB-Agent-Memory/ github.com/TencentCloud/TencentDB-Agent-Memory (MIT)
  vendor/ponytail/             github.com/DietrichGebert/ponytail  (MIT)
  vendor/Agent-Reach/          github.com/Panniantong/Agent-Reach  (MIT)
  vendor/firecrawl/            github.com/firecrawl/firecrawl      (MIT/AGPL see repo)
  vendor/firecrawl-py/         github.com/firecrawl/firecrawl-py   (MIT)
  vendor/voicebox/             github.com/jamiepine/voicebox       (MIT)
  vendor/openwork/             github.com/modelstudioai/openwork   (MIT)
  vendor/reef/                  github.com/diepzee/reef              (AGPL-3.0)
  vendor/agency-agents/         github.com/msitarzewski/agency-agents (MIT)
  vendor/codebase-memory-mcp/   github.com/DeusData/codebase-memory-mcp (MIT)
  vendor/orca/                  github.com/stablyai/orca             (MIT)
  vendor/OpenMontage/           github.com/calesthio/OpenMontage     (AGPL-3.0)
"""
import sys
from pathlib import Path

VENDOR_DIR = Path(__file__).resolve().parent.parent / "vendor"


def ensure_vendor_path(*names):
    """Ensure each vendor/<name> directory is on sys.path (so `import`
    finds packages inside them). Returns VENDOR_DIR."""
    for name in names:
        p = VENDOR_DIR / name
        if p.is_dir() and str(p) not in sys.path:
            sys.path.insert(0, str(p))
    return VENDOR_DIR


def ensure_scrapling():
    """Make the vendored Scrapling package importable (fallback to pip)."""
    ensure_vendor_path("Scrapling")
    return VENDOR_DIR / "Scrapling"


def ensure_agent_reach():
    """Make the vendored Agent-Reach package importable (fallback to pip)."""
    ensure_vendor_path("Agent-Reach")
    return VENDOR_DIR / "Agent-Reach"


def ensure_firecrawl_sdk():
    """Make the vendored firecrawl-py SDK importable (fallback to pip)."""
    ensure_vendor_path("firecrawl-py")
    return VENDOR_DIR / "firecrawl-py"


def ensure_openspace():
    """Make the optional vendored OpenSpace package importable."""
    ensure_vendor_path("OpenSpace")
    return VENDOR_DIR / "OpenSpace"


def ensure_agent_ecosystem():
    """Return the roots of the additional pinned agent projects."""
    return {
        name: VENDOR_DIR / name
        for name in ("reef", "agency-agents", "codebase-memory-mcp", "orca", "OpenMontage")
        if (VENDOR_DIR / name).is_dir()
    }


def ensure_openwolf():
    """Return the vendored OpenWolf source without starting its runtime."""
    return VENDOR_DIR / "openwolf"


def vendored(*names):
    """Return the paths of vendored items, filtering to those that exist."""
    return [p for p in (VENDOR_DIR / n for n in names) if p.exists()]
