"""OBS Studio control via obs-websocket (v5), local by default.

Enable Tools > WebSocket Server Settings in OBS and note host/port.
Simplest setup: leave authentication off. Config in data/obs.json:
    {"host": "localhost", "port": 4455, "password": ""}

Say or type:
    "start streaming"     "stop streaming"
    "start recording"     "stop recording"
    "switch scene to <name>"

Requires `websocket-client` (pip install websocket-client). Everything
else is standard library.
"""
import json
from pathlib import Path

import config

PERMISSIONS = ["network"]
PLUGIN_NAME = "obs"
TRIGGERS = [
    "start streaming", "stop streaming",
    "start recording", "stop recording",
    "switch scene", "obs ",
]

CONFIG_FILE = config.DATA_DIR / "obs.json"


def load_config(path=None):
    path = Path(path) if path else CONFIG_FILE
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def build_identify():
    """obs-websocket 5 Identify message (op 1). Auth handshake is omitted
    for the passwordless quick-start; a future version adds the salted
    challenge for auth-enabled servers."""
    return {"op": 1, "d": {"rpcVersion": 1}}


def build_request(request_type, request_id="1", request_data=None):
    return {
        "op": 6,
        "d": {"requestType": request_type, "requestId": request_id,
              **(request_data or {})},
    }


def scene_request(scene_name):
    return build_request("SetCurrentProgramScene",
                         request_data={"sceneName": scene_name})


def send_request(cfg, request):
    """Send a request over obs-websocket and return the response dict.
    Raises on any error (so handle() can report it)."""
    import websocket
    ws_url = f"ws://{cfg.get('host', 'localhost')}:{int(cfg.get('port', 4455))}"
    ws = websocket.create_connection(ws_url, timeout=10)
    try:
        ws.send(json.dumps(build_identify()))
        # obs-websocket replies with Hello then Identified; drain them.
        for _ in range(2):
            ws.recv()
        ws.send(json.dumps(request))
        return json.loads(ws.recv())
    finally:
        ws.close()


def handle(text, context):
    low = text.lower()
    if "start streaming" in low:
        request, label = build_request("StartStream"), "Streaming started."
    elif "stop streaming" in low:
        request, label = build_request("StopStream"), "Streaming stopped."
    elif "start recording" in low:
        request, label = build_request("StartRecord"), "Recording started."
    elif "stop recording" in low:
        request, label = build_request("StopRecord"), "Recording stopped."
    elif "switch scene" in low:
        name = low.split("switch scene to", 1)[-1] if "switch scene to" in low else low.split("switch scene", 1)[-1]
        name = name.strip(" .:")
        if not name:
            return {"success": False, "message": "Which scene?"}
        request, label = scene_request(name), f"Switched to scene '{name}'."
    else:
        return {"success": False, "message": "Unknown OBS command."}

    cfg = load_config()
    if cfg is None:
        return {"success": False, "message":
                "OBS isn't configured. Create data/obs.json with host and port."}
    try:
        send_request(cfg, request)
    except ImportError:
        return {"success": False, "message": "pip install websocket-client to control OBS."}
    except Exception as e:
        return {"success": False, "message": f"OBS request failed: {e}"}
    return {"success": True, "message": label}
