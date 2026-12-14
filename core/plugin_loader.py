"""Dynamic plugin loader.

Each plugin is a standalone .py file in plugins/ that defines:

    PLUGIN_NAME = "jokes"                  # unique id
    TRIGGERS = ["tell me a joke", "joke"]   # plain substrings, checked
                                             # against the lowercased command
    def handle(text, context) -> dict:      # returns {"success": bool, "message": str}
        ...

`context` is a small dict (currently just {"user": <recognized name or
None>}) so plugins can react to who's talking without importing the
whole app.

Plugins in plugins/pending/ are NEVER auto-loaded -- they're drafts,
often LLM-generated (see llm_reasoner.generate_plugin), waiting on a
human to read them and approve() them into plugins/. This is the
actual safety mechanism behind "self-evolving" plugins: generated code
runs with the same access as the rest of the assistant, so nothing
generated ever runs without you looking at it first.

Pick distinctive TRIGGERS phrases -- plugins are checked before any
built-in intent, so an overly broad trigger like "open" would shadow
core functionality.
"""
import importlib.util
from pathlib import Path

from core.logging_utils import add_log

REQUIRED_ATTRS = ("PLUGIN_NAME", "TRIGGERS", "handle")


def _load_module(path: Path):
    spec = importlib.util.spec_from_file_location(f"jarvis_plugin_{path.stem}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class PluginLoader:
    def __init__(self, plugins_dir: Path):
        self.plugins_dir = plugins_dir
        self.pending_dir = plugins_dir / "pending"
        self.pending_dir.mkdir(exist_ok=True)
        self.plugins = {}  # name -> module
        self.load_all()

    def load_all(self):
        self.plugins = {}
        self._paths = {}
        for path in sorted(self.plugins_dir.glob("*.py")):
            if path.name.startswith("_"):
                continue
            try:
                module = _load_module(path)
                missing = [a for a in REQUIRED_ATTRS if not hasattr(module, a)]
                if missing:
                    add_log("plugins", f"Skipping {path.name}: missing {missing}")
                    continue
                self.plugins[module.PLUGIN_NAME] = module
                self._paths[module.PLUGIN_NAME] = path
                add_log("plugins", f"Loaded plugin '{module.PLUGIN_NAME}' from {path.name}")
            except Exception as e:
                add_log("plugins", f"Failed to load {path.name}: {e}")

    def triggers(self):
        """Returns [(trigger_substring, plugin_name), ...] for the intent parser."""
        out = []
        for name, module in self.plugins.items():
            for trigger in module.TRIGGERS:
                out.append((str(trigger).lower(), name))
        return out

    def permissions(self, name: str):
        """Effective permission set for a plugin (subset of 'files' |
        'network' | 'shell' | 'screen'). Prefers the declared PERMISSIONS
        manifest; if absent, statically scans the source so a plugin that
        forgets its manifest still gets gated correctly."""
        module = self.plugins.get(name)
        if module is None:
            return []
        declared = getattr(module, "PERMISSIONS", None)
        if isinstance(declared, (list, tuple, set)):
            return [str(p).lower() for p in declared]

        path = self._paths.get(name)
        if path is not None and path.exists():
            try:
                from core.skill_manager import analyze
                return sorted(analyze(path.read_text(encoding="utf-8")))
            except Exception:
                return []
        return []

    def run(self, name: str, text: str, context: dict):
        module = self.plugins.get(name)
        if not module:
            return {"success": False, "message": f"Plugin '{name}' not found."}
        try:
            return module.handle(text, context)
        except Exception as e:
            add_log("plugins", f"Plugin '{name}' crashed: {e}")
            return {"success": False, "message": f"Plugin '{name}' hit an error: {e}"}

    # --- pending (self-evolving) workflow ---
    def list_pending(self):
        return [p.stem for p in self.pending_dir.glob("*.py")]

    def approve(self, name: str):
        src = self.pending_dir / f"{name}.py"
        if not src.exists():
            return {"success": False, "message": f"No pending plugin named '{name}'."}
        dest = self.plugins_dir / f"{name}.py"
        src.rename(dest)
        self.load_all()
        return {"success": True, "message": f"Approved and loaded plugin '{name}'."}

    def reject(self, name: str):
        src = self.pending_dir / f"{name}.py"
        if not src.exists():
            return {"success": False, "message": f"No pending plugin named '{name}'."}
        src.unlink()
        return {"success": True, "message": f"Discarded pending plugin '{name}'."}
