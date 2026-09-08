"""Optional local web dashboard + API. Lets you send Jarvis commands
from a browser (handy for testing) and view recent logs. Not required
for the desktop GUI to work -- it runs alongside it.

Binds to 127.0.0.1 by default (see config.HOST): only this PC can
reach it. Privileged commands still go through the same face check as
voice/GUI commands, since ActionExecutor doesn't know or care which
interface a command came from.
"""
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from core.logging_utils import get_logs

app = FastAPI(title="Jarvis Assistant")
_assistant = None  # set by main.py via attach()


def attach(assistant):
    global _assistant
    _assistant = assistant


class CommandIn(BaseModel):
    text: str


@app.get("/", response_class=HTMLResponse)
def dashboard():
    return """
    <html><head><title>Jarvis</title>
    <style>
      body { background:#0b0f14; color:#d8e6f2; font-family: sans-serif; padding: 24px; }
      input { padding: 8px; width: 60%; }
      button { padding: 8px 16px; }
      #log { margin-top: 16px; white-space: pre-wrap; font-family: monospace; font-size: 13px; }
    </style></head>
    <body>
      <h2>Jarvis Dashboard</h2>
      <input id="cmd" placeholder="Type a command..." />
      <button onclick="send()">Send</button>
      <div id="log"></div>
      <script>
        async function send() {
          const text = document.getElementById('cmd').value;
          const res = await fetch('/api/command', {
            method: 'POST', headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({text})
          });
          const data = await res.json();
          document.getElementById('log').innerText += '\\n> ' + text + '\\n' + data.message;
        }
        async function poll() {
          const res = await fetch('/api/logs');
          const data = await res.json();
          document.getElementById('log').innerText = data.map(l => `[${l.ts}] ${l.source}: ${l.message}`).join('\\n');
        }
        setInterval(poll, 3000);
        poll();
      </script>
    </body></html>
    """


@app.post("/api/command")
def run_command(cmd: CommandIn):
    if _assistant is None:
        return {"success": False, "message": "Assistant not ready."}
    return _assistant.handle_text(cmd.text, source="web")


@app.get("/api/logs")
def logs():
    return get_logs(100)
