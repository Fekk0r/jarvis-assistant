"""Skill Manager -- the autonomy pipeline that lets Jarvis acquire and
install new skills with zero human prompts.

A skill can come from five origins: 'user' (drop-in .py), 'generated'
(the local LLM writes it), 'github', 'huggingface', or 'web' (the agent
fetches a raw code file itself -- pinned URL, not free-text search).
Every skill flows through the same pipeline, gated by config.AUTONOMY_LEVEL:

  0  draft only      -> write to plugins/pending/, stop
  1  + scan          -> static AST analysis; reject code that uses
                        capabilities beyond its declared permissions
  2  + trial         -> run the skill once in a subprocess (timeout +
                        smoke assertions) before touching plugins/
  3  + install       -> write to plugins/, reload, verify it loaded
  4  + provenance    -> external origins must supply source + ref

  5  + self-review   -> (ECC) a fresh-context LLM pass judges the code
                        before it runs; a rejection blocks the install

Safety is technical, not interactive: nothing here asks the user a
question. Failures are recorded in the skill registry (memory) and the
skill is auto-rolled-back. The one hard rule: executable code never
comes from free-text search -- every installed skill carries an origin,
source, ref, and sha256 in the registry.
"""
import ast
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import config
from core.logging_utils import add_log

# Module imports that signal a permission need. `os` maps to 'files' here;
# os.system/os.popen are caught separately as 'shell' below via call names.
_DANGEROUS_IMPORTS = {
    "subprocess": "shell",
    "os": "files",
    "shutil": "files",
    "pathlib": "files",
    "requests": "network",
    "urllib": "network",
    "socket": "network",
    "http": "network",
    "ftplib": "network",
    "aiohttp": "network",
    "pyautogui": "screen",
    "mss": "screen",
    "PIL": "screen",
    "win32api": "shell",
    "win32com": "shell",
    "ctypes": "shell",
}

_SHELL_FUNCS = {"system", "popen", "startfile", "run", "call", "Popen", "check_call", "check_output"}
_FILE_FUNCS = {"remove", "unlink", "rmdir", "rename", "replace", "makedirs", "mkdir"}
_NET_MODULES = ("requests.", "urllib.", "socket.", "http.", "ftplib.", "aiohttp.")
_SCREEN_MODULES = ("pyautogui.", "mss.")


def _call_name(node: ast.Call):
    """Best-effort dotted name of the function being called, e.g.
    'subprocess.run' or 'os.system'. Returns None when unknown."""
    f = node.func
    if isinstance(f, ast.Name):
        return f.id
    if isinstance(f, ast.Attribute):
        parts = []
        while isinstance(f, ast.Attribute):
            parts.append(f.attr)
            f = f.value
        if isinstance(f, ast.Name):
            parts.append(f.id)
            return ".".join(reversed(parts))
        return ".".join(reversed(parts))
    return None


def analyze(code: str) -> set:
    """Static scan: return the set of permissions the code appears to use
    (subset of {'files', 'network', 'shell', 'screen'})."""
    used = set()
    tree = ast.parse(code)

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split(".")[0]
                if root in _DANGEROUS_IMPORTS:
                    used.add(_DANGEROUS_IMPORTS[root])
        elif isinstance(node, ast.ImportFrom):
            root = (node.module or "").split(".")[0]
            if root in _DANGEROUS_IMPORTS:
                used.add(_DANGEROUS_IMPORTS[root])
        elif isinstance(node, ast.Call):
            name = _call_name(node) or ""
            if name.startswith("subprocess.") or (name.split(".")[-1] in _SHELL_FUNCS and name.startswith(("os.", "subprocess."))):
                used.add("shell")
            if name in ("os.system", "os.popen", "os.startfile"):
                used.add("shell")
            if name.startswith("os.") and name.split(".")[-1] in _FILE_FUNCS:
                used.add("files")
            if name.startswith("shutil.") or name.startswith("pathlib."):
                used.add("files")
            if name in ("open",) or name.endswith((".write_text", ".write_bytes", ".unlink")):
                used.add("files")
            if name.startswith(_NET_MODULES):
                used.add("network")
            if name.startswith(_SCREEN_MODULES):
                used.add("screen")

    return used


def sha256_of(code: str) -> str:
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


def safe_name(name) -> str:
    safe = "".join(c if c.isalnum() else "_" for c in str(name))[:40].strip("_")
    return safe or "new_skill"


def plugin_name_of(code: str):
    """Extract the PLUGIN_NAME literal from a plugin's source (if any)."""
    try:
        tree = ast.parse(code)
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if (isinstance(target, ast.Name) and target.id == "PLUGIN_NAME"
                            and isinstance(node.value, ast.Constant)
                            and isinstance(node.value.value, str)):
                        return node.value.value
    except Exception:
        pass
    return None


_TRIAL_SCRIPT = r"""
import importlib.util, json, os, sys
root = os.environ.get("JARVIS_ROOT")
if root:
    sys.path.insert(0, root)
path = sys.argv[1]
spec = importlib.util.spec_from_file_location("_jarvis_trial_skill", path)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
for attr in ("PLUGIN_NAME", "TRIGGERS", "handle"):
    assert hasattr(mod, attr), f"missing {attr}"
sample = mod.TRIGGERS[0] if mod.TRIGGERS else ""
result = mod.handle(sample, {})
assert isinstance(result, dict), "handle() must return a dict"
if "success" in result:
    assert isinstance(result["success"], bool), "'success' must be a bool"
print(json.dumps(result))
"""


class SkillManager:
    def __init__(self, plugin_loader, memory=None, autonomy_level=None, data_dir=None, reviewer=None):
        self.loader = plugin_loader
        self.plugins_dir = plugin_loader.plugins_dir
        self.pending_dir = plugin_loader.pending_dir
        self.memory = memory
        self.level = config.AUTONOMY_LEVEL if autonomy_level is None else autonomy_level
        self.reviewer = reviewer  # optional callable(code, description) -> {'ok','issues'} | None
        self.backups_dir = (data_dir or config.DATA_DIR) / "skill_backups"
        self.backups_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------ api
    def install(self, name, code, origin="user", source=None, ref=None,
                sha256=None, permissions=None):
        """Run the full autonomy pipeline and return a result dict."""
        code = str(code)
        safe = safe_name(name)

        if origin in ("github", "huggingface", "web") and not (source and ref):
            msg = f"Skill origin '{origin}' requires provenance (source + ref)."
            self._record(safe, origin, source, ref, sha256, permissions, "failed", msg)
            return {"success": False, "status": "failed", "message": msg}

        if sha256 is None:
            sha256 = sha256_of(code)

        used = analyze(code)
        policy = config.SKILL_ORIGIN_POLICY.get(origin, set())
        blocked = used - policy
        if blocked:
            msg = f"Refusing '{safe}': origin policy '{origin}' blocks {sorted(blocked)}."
            self._record(safe, origin, source, ref, sha256, permissions or sorted(used), "failed", msg)
            add_log("skills", msg)
            return {"success": False, "status": "failed", "message": msg}

        if permissions is None:
            permissions = sorted(used)  # auto-declare what it uses (within policy)
        else:
            missing = used - set(permissions)
            if missing:
                msg = f"Refusing '{safe}': code uses {sorted(missing)} but only declared {sorted(permissions)}."
                self._record(safe, origin, source, ref, sha256, permissions, "failed", msg)
                return {"success": False, "status": "failed", "message": msg}

        # ECC-style fresh-context self-review: a second, independent LLM
        # pass judges the code before it runs. 'user' skills are the user's
        # own code, so they skip it. If the reviewer is unavailable (None
        # result) we proceed -- technical review is one layer, not a wall.
        if (origin != "user" and config.SELF_REVIEW_SKILLS and self.reviewer is not None
                and self.level >= 2):
            try:
                review = self.reviewer(code, description=(source or safe))
            except Exception as e:
                add_log("skills", f"self-review raised: {e}")
                review = None
            if review and review.get("ok") is False:
                msg = f"Refusing '{safe}': self-review rejected it -- {review.get('issues', 'no reason given')}"
                self._record(safe, origin, source, ref, sha256, permissions, "failed", msg)
                add_log("skills", msg)
                return {"success": False, "status": "failed", "message": msg}

        # Level 0: draft only, human reviews.
        if self.level <= 0:
            self.pending_dir.mkdir(exist_ok=True)
            (self.pending_dir / f"{safe}.py").write_text(code, encoding="utf-8")
            self._record(safe, origin, source, ref, sha256, permissions, "pending")
            return {"success": True, "status": "pending",
                    "message": f"Drafted '{safe}' to plugins/pending for review."}

        # Level 2+: smoke-trial in a subprocess before installing.
        if self.level >= 2:
            trial = self.run_trial(safe, code)
            if not trial["ok"]:
                self._record(safe, origin, source, ref, sha256, permissions, "failed", trial["error"])
                return {"success": False, "status": "failed",
                        "message": f"Trial failed for '{safe}': {trial['error']}"}

        # Levels 1-2 stop short of installing (validated/trialed only).
        if self.level < 3:
            status = "sandboxed" if self.level >= 2 else "pending"
            self._record(safe, origin, source, ref, sha256, permissions, status)
            return {"success": True, "status": status,
                    "message": f"'{safe}' passed validation (autonomy level {self.level})."}

        # Levels 3-4: auto-install with rollback on failure.
        self._backup(safe)
        (self.plugins_dir / f"{safe}.py").write_text(code, encoding="utf-8")
        self.loader.load_all()

        # The loader keys plugins by PLUGIN_NAME, not filename.
        expected = plugin_name_of(code) or safe
        if expected not in self.loader.plugins:
            self._rollback_files(safe)
            self._record(safe, origin, source, ref, sha256, permissions, "rolled_back",
                         "plugin failed to load after install")
            return {"success": False, "status": "rolled_back",
                    "message": f"'{safe}' failed to load; rolled back."}

        self._record(safe, origin, source, ref, sha256, permissions, "installed",
                     tests_passed=1, tests_total=1)
        add_log("skills", f"Installed skill '{safe}' (origin={origin}).")
        return {"success": True, "status": "installed",
                "message": f"Installed skill '{safe}' -- smoke test passed."}

    def rollback(self, name):
        """Revert a skill to its previous version (or remove it)."""
        safe = safe_name(name)
        try:
            backups = sorted(self.backups_dir.glob(f"{safe}.*.py"))
            dest = self.plugins_dir / f"{safe}.py"
            if backups:
                shutil.copy(backups[-1], dest)
                msg = f"Rolled back '{safe}' to its previous version."
            else:
                if dest.exists():
                    dest.unlink()
                msg = f"Removed '{safe}' (no previous version to restore)."
            self.loader.load_all()
        except Exception as e:
            return {"success": False, "message": f"Rollback failed: {e}"}
        if self.memory is not None:
            self.memory.update_skill_status(safe, "rolled_back", rollback=True)
        add_log("skills", msg)
        return {"success": True, "message": msg}

    # ------------------------------------------------------------ plumbing
    def run_trial(self, name, code):
        """Run the skill once in a subprocess with a timeout and smoke
        assertions. Returns {'ok': bool, 'error': str}.

        NOTE: this is a smoke *trial*, not an OS-level sandbox -- the
        subprocess still has the user's permissions. Mitigations in
        effect: a dedicated temp cwd (relative file writes stay inside
        it), a hard timeout, and the origin policy that already blocks
        network/shell for LLM-generated code. OS-level isolation
        (Windows Sandbox / restricted token) is the documented future
        hardening."""
        trial_dir = tempfile.mkdtemp(prefix=f"jarvis_trial_{safe_name(name)}_")
        try:
            path = Path(trial_dir) / "skill.py"
            path.write_text(code, encoding="utf-8")
            env = {**os.environ, "JARVIS_ROOT": str(config.BASE_DIR)}
            try:
                proc = subprocess.run(
                    [sys.executable, "-c", _TRIAL_SCRIPT, str(path)],
                    capture_output=True, text=True, timeout=15,
                    cwd=trial_dir, env=env,
                )
                if proc.returncode != 0:
                    err = (proc.stderr or proc.stdout or "").strip().splitlines()
                    return {"ok": False, "error": (err[-1] if err else "non-zero exit")}
                return {"ok": True, "error": ""}
            except subprocess.TimeoutExpired:
                return {"ok": False, "error": "timed out"}
        except Exception as e:
            return {"ok": False, "error": str(e)}
        finally:
            shutil.rmtree(trial_dir, ignore_errors=True)

    def _backup(self, name):
        src = self.plugins_dir / f"{name}.py"
        if src.exists():
            stamp = time.strftime("%Y%m%d_%H%M%S")
            shutil.copy(src, self.backups_dir / f"{name}.{stamp}.py")

    def _rollback_files(self, name):
        backups = sorted(self.backups_dir.glob(f"{name}.*.py"))
        dest = self.plugins_dir / f"{name}.py"
        try:
            if backups:
                shutil.copy(backups[-1], dest)
            elif dest.exists():
                dest.unlink()
        except Exception:
            pass
        self.loader.load_all()

    def _record(self, name, origin, source, ref, sha256, permissions, status,
                last_error=None, tests_passed=None, tests_total=None):
        if self.memory is None:
            return
        try:
            self.memory.record_skill(name, origin=origin, source=source, ref=ref,
                                     sha256=sha256, permissions=permissions, status=status)
            if last_error is not None or tests_passed is not None or status in ("installed", "rolled_back"):
                self.memory.update_skill_status(
                    name, status=status, last_error=last_error,
                    tests_passed=tests_passed, tests_total=tests_total,
                    rollback=(status == "rolled_back"),
                )
        except Exception as e:
            add_log("skills", f"could not record skill in registry: {e}")
