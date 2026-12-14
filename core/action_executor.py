"""Executes a parsed intent. This is the one place system-level actions
happen, so privilege checks and the autonomous safety/audit policy live
here regardless of whether the intent came from the fast keyword parser,
the local LLM, or a plugin trigger.

Adding a new built-in action is just adding one `_do_<intent>` method
below -- no giant if/elif chain to maintain.
"""
import os
import datetime
import subprocess
import webbrowser
import urllib.parse

try:
    import psutil
except ImportError:
    psutil = None

from core.logging_utils import add_log
from core import window_manager
from config import PRIVILEGED_INTENTS, DANGEROUS_INTENTS

try:
    import pyautogui
    pyautogui.FAILSAFE = True
except ImportError:
    pyautogui = None


class ActionExecutor:
    def __init__(self, data_dir, apps, file_index, plugin_loader, llm_reasoner, config,
                 memory=None, skill_manager=None, reminders=None,
                 knowledge=None, automation=None, evolution=None):
        self.data_dir = data_dir
        self.apps = apps
        self.file_index = file_index
        self.plugins = plugin_loader
        self.llm = llm_reasoner
        self.config = config
        self.memory = memory
        self.skill_manager = skill_manager
        self.reminders = reminders
        self.knowledge = knowledge
        self.automation = automation
        self.evolution = evolution
        self.screenshot_dir = data_dir / "screenshots"
        self.screenshot_dir.mkdir(exist_ok=True)

    def execute(self, intent_data: dict, user: str, confirmed: bool = False):
        intent = str(intent_data.get("intent", "unknown"))
        arg = intent_data.get("arg")

        if intent in PRIVILEGED_INTENTS and not user:
            return {"success": False, "message": "Face authentication required for that action."}

        auto_execute = (
            intent in DANGEROUS_INTENTS
            and not confirmed
            and getattr(self.config, "AUTONOMY_LEVEL", 0) >= 4
            and not getattr(self.config, "REQUIRE_ACTION_CONFIRMATION", True)
        )
        if intent in DANGEROUS_INTENTS and not confirmed and not auto_execute:
            return {
                "success": False,
                "needs_confirmation": True,
                "message": "Confirmation required.",
                "intent_data": intent_data,
            }
        if auto_execute:
            add_log("autonomy", f"Auto-executing dangerous intent '{intent}' without a prompt.")

        try:
            handler = getattr(self, f"_do_{intent}", None)
            if handler is None:
                return {"success": False, "message": f"I did not understand that. I heard: {arg or ''}"}
            return handler(arg, user, intent_data)
        except Exception as e:
            add_log("action", f"Action '{intent}' failed: {e}")
            return {"success": False, "message": f"Action failed: {e}"}

    # ---- basic ----
    def _do_greet(self, arg, user, data):
        return {"success": True, "message": f"Hello {user or 'operator'}. Systems online."}

    def _do_identity(self, arg, user, data):
        return {
            "success": True,
            "message": (
                "I'm Jarvis, a voice assistant that runs entirely on this PC -- "
                "no cloud calls, no accounts. I handle system commands directly "
                "and hand anything else to a local language model."
            ),
        }

    def _do_thanks(self, arg, user, data):
        return {"success": True, "message": "You're welcome."}

    def _do_goodbye(self, arg, user, data):
        return {"success": True, "message": "Goodbye. I'll be here when you need me."}

    def _do_time(self, arg, user, data):
        return {"success": True, "message": f"It is {datetime.datetime.now().strftime('%I:%M %p')}."}

    def _do_date(self, arg, user, data):
        return {"success": True, "message": f"Today is {datetime.datetime.now().strftime('%A, %B %d, %Y')}."}

    def _do_stats(self, arg, user, data):
        if psutil is None:
            return {"success": False, "message": "psutil isn't installed; can't read system stats."}
        cpu = psutil.cpu_percent(interval=0.1)
        memory = psutil.virtual_memory().percent
        system_drive = os.environ.get("SystemDrive", "C:") + "\\"
        disk = psutil.disk_usage(system_drive).percent
        message = f"CPU {cpu} percent. Memory {memory} percent. Disk {disk} percent."

        battery = getattr(psutil, "sensors_battery", None)
        if callable(battery):
            info = battery()
            if info:
                message += f" Battery {info.percent:.0f} percent."
        return {"success": True, "message": message}

    def _do_screenshot(self, arg, user, data):
        if pyautogui is None:
            return {"success": False, "message": "pyautogui not installed."}
        filename = datetime.datetime.now().strftime("screenshot_%Y%m%d_%H%M%S.png")
        path = self.screenshot_dir / filename
        pyautogui.screenshot(str(path))
        return {"success": True, "message": f"Screenshot saved to {path}"}

    def _do_volume_up(self, arg, user, data):
        if pyautogui:
            pyautogui.press("volumeup")
        return {"success": True, "message": "Volume increased."}

    def _do_volume_down(self, arg, user, data):
        if pyautogui:
            pyautogui.press("volumedown")
        return {"success": True, "message": "Volume decreased."}

    def _do_mute(self, arg, user, data):
        if pyautogui:
            pyautogui.press("volumemute")
        return {"success": True, "message": "Volume toggled."}

    def _do_lock(self, arg, user, data):
        subprocess.Popen(["rundll32.exe", "user32.dll,LockWorkStation"])
        return {"success": True, "message": "Locking Windows."}

    def _do_assistant_lock(self, arg, user, data):
        # The actual overlay is a GUI concern; main.py watches for this
        # signal and shows gui/lock_screen.py's LockScreen.
        return {"success": True, "message": "Locking Jarvis.", "signal": "assistant_lock"}

    def _do_shutdown(self, arg, user, data):
        subprocess.Popen(["shutdown", "/s", "/t", "10"])
        return {"success": True, "message": "Shutting down in 10 seconds. Say cancel shutdown to stop."}

    def _do_restart(self, arg, user, data):
        subprocess.Popen(["shutdown", "/r", "/t", "10"])
        return {"success": True, "message": "Restarting in 10 seconds. Say cancel shutdown to stop."}

    def _do_cancel_shutdown(self, arg, user, data):
        subprocess.Popen(["shutdown", "/a"])
        return {"success": True, "message": "Shutdown cancelled."}

    def _do_open_url(self, arg, user, data):
        webbrowser.open(str(arg))
        return {"success": True, "message": f"Opening {arg}"}

    def _do_search(self, arg, user, data):
        query = str(arg).strip()
        webbrowser.open("https://www.google.com/search?q=" + urllib.parse.quote(query))
        return {"success": True, "message": f"Searching for {query}"}

    def _do_open_app(self, arg, user, data):
        app_key = str(arg).lower()
        exe = self.apps.get(app_key)
        if not exe:
            return {"success": False, "message": f"'{arg}' is not in the app allowlist. Add it to data/apps.json."}
        try:
            if exe.endswith(":") or exe.startswith("http"):
                os.startfile(exe)
            else:
                subprocess.Popen([exe])
        except Exception:
            # `start` is a cmd builtin, so it still needs `cmd /c`, but no
            # shell=True: the exe string is passed as an argument, not
            # interpreted by a shell.
            subprocess.Popen(["cmd", "/c", "start", "", exe])
        return {"success": True, "message": f"Opening {app_key}."}

    def _do_help(self, arg, user, data):
        message = (
            "Try: open notepad, minimize chrome, snap left edge, find document "
            "budget, system status, tell me a joke, lock computer, remember "
            "the wifi password is hunter2, remind me to call mom in 10 minutes, "
            "what's on my screen, or just ask me a question."
        )
        return {"success": True, "message": message}

    def _do_stop_listening(self, arg, user, data):
        return {"success": True, "message": "Voice listening stopped.", "signal": "stop_listening"}

    def _do_start_listening(self, arg, user, data):
        return {"success": True, "message": "Voice listening started.", "signal": "start_listening"}

    # ---- window management ----
    def _do_window(self, arg, user, data):
        action, target = arg["action"], arg["target"]
        return window_manager.act_on_window(action, target)

    def _do_list_windows(self, arg, user, data):
        windows = window_manager.list_windows()
        if not windows:
            return {"success": True, "message": "No open windows found."}
        titles = ", ".join(title for _, title in windows[:8])
        return {"success": True, "message": f"Open windows: {titles}"}

    # ---- file search ----
    def _do_file_search(self, arg, user, data):
        results = self.file_index.search(str(arg))
        if not results:
            return {"success": False, "message": f"No file matching '{arg}' found."}
        name, path = results[0]
        os.startfile(path)
        return {"success": True, "message": f"Opening {name}."}

    # ---- memory (facts / episodes) ----
    def _do_remember_fact(self, arg, user, data):
        if self.memory is None:
            return {"success": False, "message": "Memory isn't available."}
        arg = str(arg).strip()
        if not arg:
            return {"success": False, "message": "Remember what?"}
        if " is " in arg:
            key, value = arg.split(" is ", 1)
        elif " = " in arg:
            key, value = arg.split(" = ", 1)
        else:
            key, value = arg, "true"
        self.memory.remember_fact(key.strip(), value.strip())
        return {"success": True, "message": f"Remembered {key.strip()}."}

    def _do_recall_fact(self, arg, user, data):
        if self.memory is None:
            return {"success": False, "message": "Memory isn't available."}
        query = str(arg).strip()
        fact = self.memory.recall_fact(query)
        if fact is None:
            results = self.memory.search_facts(query, limit=1)
            if results:
                fact = results[0]
            # Semantic fallback: exact/close keyword match failed, but the
            # embeddings (if enabled) can still find the right fact.
            elif getattr(self.memory, "embedder", None) is not None:
                sem = self.memory.semantic_search(query, kind="fact", limit=1)
                if sem:
                    fact = sem[0]
        if fact:
            return {"success": True, "message": f"{fact['key']}: {fact['value']}."}
        return {"success": True,
                "message": f"I don't have anything about '{query}' yet. Say 'remember X is Y' to teach me."}

    def _do_forget_fact(self, arg, user, data):
        if self.memory is None:
            return {"success": False, "message": "Memory isn't available."}
        key = str(arg).strip()
        if self.memory.forget_fact(key):
            return {"success": True, "message": f"Forgot '{key}'."}
        return {"success": True, "message": f"I didn't have anything stored as '{key}'."}

    def _do_recent_episodes(self, arg, user, data):
        if self.memory is None:
            return {"success": False, "message": "Memory isn't available."}
        episodes = self.memory.recent_episodes(limit=8)
        if not episodes:
            return {"success": True, "message": "No recent activity logged yet."}
        lines = [f"{e['ts']} {e['summary']}" for e in episodes]
        return {"success": True, "message": "Recent activity: " + " | ".join(lines)}

    def _do_list_skills(self, arg, user, data):
        names = []
        if self.memory is not None:
            for skill in self.memory.list_skills():
                names.append(f"{skill['name']} ({skill['status']})")
        if not names:
            names = sorted(self.plugins.plugins.keys())
        if not names:
            return {"success": True, "message": "No skills installed yet."}
        return {"success": True, "message": "Skills: " + ", ".join(names)}

    # ---- reminders / timers ----
    def _do_remind(self, arg, user, data):
        if self.reminders is None:
            return {"success": False, "message": "Reminders aren't available."}
        from core.reminders import parse_reminder
        try:
            due, message = parse_reminder(str(arg))
        except ValueError as e:
            return {"success": False, "message": str(e)}
        self.reminders.schedule(message, due)
        return {"success": True, "message": f"Reminder set: {message}."}

    def _do_timer(self, arg, user, data):
        if self.reminders is None:
            return {"success": False, "message": "Timers aren't available."}
        from core.reminders import parse_reminder
        try:
            due, _ = parse_reminder(str(arg))
        except ValueError as e:
            return {"success": False, "message": str(e)}
        self.reminders.schedule("Timer", due)
        return {"success": True, "message": "Timer set."}

    def _do_list_reminders(self, arg, user, data):
        if self.reminders is None:
            return {"success": False, "message": "Reminders aren't available."}
        items = self.reminders.list()
        if not items:
            return {"success": True, "message": "No reminders or timers set."}
        import datetime
        lines = []
        for r in items:
            try:
                due = datetime.datetime.fromisoformat(r["due_at"]).strftime("%H:%M")
            except Exception:
                due = r["due_at"]
            lines.append(f"#{r['id']} {r['text']} at {due}")
        return {"success": True, "message": "Reminders: " + " | ".join(lines)}

    def _do_cancel_reminder(self, arg, user, data):
        if self.reminders is None:
            return {"success": False, "message": "Reminders aren't available."}
        if self.reminders.cancel(str(arg)):
            return {"success": True, "message": "Reminder cancelled."}
        return {"success": True, "message": f"No reminder matching '{arg}' found."}

    def _do_cancel_all_reminders(self, arg, user, data):
        if self.reminders is None:
            return {"success": False, "message": "Reminders aren't available."}
        n = self.reminders.clear()
        return {"success": True, "message": f"Cleared {n} reminder(s)."}

    # ---- RAG over local documents ----
    def _do_ask_documents(self, arg, user, data):
        if self.knowledge is None:
            return {"success": False, "message": "Document search isn't available."}
        question = str(arg).strip()
        chunks = self.knowledge.query(question, top_k=self.config.RAG_TOP_K)
        if not chunks:
            return {"success": False, "message":
                    "I couldn't find anything about that in your files. "
                    "Try putting the file in Desktop/Documents/Downloads."}

        # Grounded answer via the local LLM when available.
        if self.llm is not None and hasattr(self.llm, "answer_with_context"):
            answer = self.llm.answer_with_context(
                question, [(text, path) for text, path, _sim in chunks])
            if answer:
                return {"success": True, "message": answer}

        # No LLM: return the top snippets with their file paths.
        lines = []
        for text, path, sim in chunks[:2]:
            snippet = " ".join(text.split())[:280]
            name = path.replace("\\", "/").split("/")[-1]
            lines.append(f"{snippet}... ({name})")
        return {"success": True, "message": "Found: " + " | ".join(lines)}

    # ---- notifications (fired by scheduled automations) ----
    def _do_notify(self, arg, user, data):
        return {"success": True, "message": str(arg)}

    # ---- scheduled automations ----
    def _do_schedule(self, arg, user, data):
        if self.automation is None:
            return {"success": False, "message": "Automations aren't available."}
        from core.automation import parse_schedule
        from core.intent_parser import parse_command
        try:
            spec, command_text = parse_schedule(str(arg))
        except ValueError as e:
            return {"success": False, "message": str(e)}
        intent_data = parse_command(command_text)
        if intent_data.get("intent") in ("unknown", None, "chat"):
            return {"success": False, "message": f"I don't know how to do '{command_text}' yet."}
        # A recurring "remind me to X" is a notification, not a one-shot
        # timer (which would just error when it fires).
        if intent_data.get("intent") == "remind":
            intent_data = {"intent": "notify", "arg": intent_data.get("arg", command_text)}
        self.automation.add(spec, intent_data)
        return {"success": True, "message": f"Scheduled: {command_text}."}

    def _do_list_schedules(self, arg, user, data):
        if self.automation is None:
            return {"success": False, "message": "Automations aren't available."}
        items = self.automation.list()
        if not items:
            return {"success": True, "message": "No automations scheduled."}
        lines = []
        for s in items:
            spec = s["spec"]
            intent = s["intent_data"].get("intent", "?")
            if spec.get("type") == "interval":
                when = f"every {spec.get('seconds', 0)}s"
            else:
                when = f"{spec.get('time', '?')} on {spec.get('days', [])}"
            lines.append(f"#{s['id']} {when} -> {intent}")
        return {"success": True, "message": "Automations: " + " | ".join(lines)}

    def _do_cancel_schedule(self, arg, user, data):
        if self.automation is None:
            return {"success": False, "message": "Automations aren't available."}
        if self.automation.cancel(str(arg).strip()):
            return {"success": True, "message": "Automation cancelled."}
        return {"success": True, "message": f"No automation matching '{arg}' found."}

    # ---- self-evolution ----
    def _do_analyze_activity(self, arg, user, data):
        if self.evolution is None:
            return {"success": False, "message": "Self-evolution isn't available."}
        patterns = self.evolution.patterns()
        if not patterns:
            return {"success": True, "message":
                    "No clear patterns yet. Keep using me and I'll look for things to automate."}
        top = ", ".join(f"'{cat}' ({n}x)" for cat, n in patterns[:5])
        created = self.evolution.propose()
        return {"success": True, "message":
                f"I noticed: {top}. {created} suggestion(s) recorded -- say 'any suggestions' to see them."}

    def _do_list_suggestions(self, arg, user, data):
        if self.memory is None:
            return {"success": False, "message": "Suggestions aren't available."}
        suggestions = self.memory.list_suggestions()
        if not suggestions:
            return {"success": True, "message": "No suggestions yet. Keep using me -- I'll find things to improve."}
        lines = [f"#{s['id']} {s['text']}" for s in suggestions[:8]]
        return {"success": True, "message": "Suggestions: " + " | ".join(lines)}

    # ---- diagnostics / self check ----
    def _do_doctor(self, arg, user, data):
        from core.diagnostics import run_diagnostics, summarize
        try:
            checks = run_diagnostics()
        except Exception as e:
            return {"success": False, "message": f"Diagnostics failed: {e}"}
        return {"success": True, "message": "Diagnostics: " + summarize(checks)}

    def _do_reindex(self, arg, user, data):
        if self.knowledge is None:
            return {"success": False, "message": "Document search isn't available."}
        import threading

        def _work():
            try:
                n = self.knowledge.index_files()
                add_log("knowledge", f"Manual reindex complete: {n} document(s).")
            except Exception as e:
                add_log("knowledge", f"Reindex failed: {e}")

        threading.Thread(target=_work, daemon=True).start()
        return {"success": True, "message": "Reindexing your files in the background."}

    # ---- screen reading (local OCR) ----
    def _do_read_screen(self, arg, user, data):
        try:
            from core import screen
        except Exception as e:
            return {"success": False, "message": f"Screen reader unavailable: {e}"}
        text = screen.capture_and_ocr()
        if text:
            return {"success": True, "message": f"On screen: {text[:500]}"}
        return {"success": False,
                "message": "I couldn't read the screen. Screen capture or OCR isn't available on this machine."}

    # ---- web ingestion (Crawl4AI -> RAG) ----
    def _do_ingest_url(self, arg, user, data):
        if self.knowledge is None:
            return {"success": False, "message": "Document search isn't available."}
        from core import web
        url = str(arg or "").strip()
        if not url.lower().startswith(("http://", "https://")):
            return {"success": False, "message": "Give me a URL, e.g. https://en.wikipedia.org/wiki/X"}
        text = web.crawl(url)
        if not text:
            return {"success": False, "message": f"I couldn't read {url}."}
        n = self.knowledge.add_document(url, text)
        return {"success": True,
                "message": f"Ingested {url} ({n} chunks). Ask me about it with "
                           f"'search my files for <topic>'."}

    # ---- plugins / self-evolving ----
    def _do_plugin(self, arg, user, data):
        name = data.get("plugin")
        # Skills that need shell/network/screen are system-powerful: gate
        # them behind face auth, same as the privileged built-in intents.
        declared = set(self.plugins.permissions(name))
        if declared & {"shell", "network", "screen"} and not user:
            return {"success": False, "message": "Face authentication required for that skill."}
        return self.plugins.run(name, arg, {"user": user})

    def _do_generate_plugin(self, arg, user, data):
        if self.llm is None:
            return {"success": False, "message": "Local LLM not configured."}

        template = (
            'PLUGIN_NAME = "unique_id"\n'
            'TRIGGERS = ["phrase that activates this", "another phrase"]\n'
            "def handle(text, context) -> dict:\n"
            '    return {"success": True, "message": "..."}\n'
        )
        code = self.llm.generate_plugin(str(arg), template)
        if not code:
            return {"success": False, "message": "Couldn't reach the local LLM to draft that plugin."}

        safe_name = "".join(c if c.isalnum() else "_" for c in str(arg))[:40].strip("_") or "new_plugin"

        # Full-auto pipeline (see core/skill_manager.py). At autonomy
        # level 4 this scans, trials, installs, and rolls back if needed --
        # no human approval step.
        if self.skill_manager is not None:
            return self.skill_manager.install(safe_name, code, origin="generated")

        # Fallback: draft-only, the old review-gated behavior.
        pending_path = self.plugins.pending_dir / f"{safe_name}.py"
        pending_path.write_text(code, encoding="utf-8")
        return {
            "success": True,
            "message": (
                f"Drafted a new skill in plugins/pending/{safe_name}.py. "
                f"Review the code, then say approve plugin {safe_name} to enable it."
            ),
        }

    def _do_list_pending_plugins(self, arg, user, data):
        pending = self.plugins.list_pending()
        if not pending:
            return {"success": True, "message": "No pending plugins waiting for review."}
        return {"success": True, "message": "Pending plugins: " + ", ".join(pending)}

    def _do_fetch_skill(self, arg, user, data):
        """Acquire a skill from the open web ('agent reach').

        Two forms:
          * "fetch skill <url>" -- pin a raw code URL (GitHub/HuggingFace
            blob, gist, raw file) and download it.
          * "find me a skill for <thing>" -- search the web, take the top
            hit, and download it.

        Code flows through the full pipeline (provenance -> scan ->
        self-review -> trial -> install -> rollback); it never executes
        straight from the download. See core/skill_manager.py.
        """
        import re as _re

        from core import web
        from core.skill_manager import plugin_name_of, safe_name

        if self.skill_manager is None:
            return {"success": False, "message": "Skill pipeline isn't available."}
        if not self.config.WEB_ENABLED:
            return {"success": False, "message": "Web access is disabled in config."}

        target = str(arg or "").strip()
        if not target:
            return {"success": False, "message": "Give me a URL or a thing to find a skill for."}

        url = target if target.lower().startswith(("http://", "https://")) else None
        if url is None:
            results = web.search(f"{target} github python skill", limit=3)
            if not results:
                return {"success": False, "message": f"I couldn't find a skill for '{target}' online."}
            # Prefer a pinned code-hosting link when one of the results is.
            url = next((r["url"] for r in results
                        if "github.com" in r["url"] or "huggingface.co" in r["url"] or "gist.github" in r["url"]),
                       results[0]["url"])

        code = web.fetch_code(url)
        if not code:
            return {"success": False, "message": f"I couldn't download code from {url}."}
        if _re.match(r"\s*(<!doctype|<html|<head|<body)", code, _re.IGNORECASE):
            return {"success": False,
                    "message": f"{url} looks like a page, not a raw code file. Give me a raw URL."}

        name = plugin_name_of(code) or safe_name(url.rstrip("/").split("/")[-1].replace(".py", ""))
        result = self.skill_manager.install(name, code, origin="web", source=url, ref=url)
        if result.get("success"):
            result["message"] = f"Fetched '{name}' from the web: {result.get('message', 'done')}"
        return result


    def _do_approve_plugin(self, arg, user, data):
        return self.plugins.approve(str(arg))

    def _do_reject_plugin(self, arg, user, data):
        return self.plugins.reject(str(arg))
