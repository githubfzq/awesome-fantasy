#!/usr/bin/env python3
"""Direct WebDriverAgent HTTP helpers for gestures and native screenshots.

Use only BETWEEN PUA tool calls (not concurrently with a running PUA action).
Session ID and local port are resolved dynamically (never hardcode a session UUID).

Usage:
  python3 wda_raw.py drag X1 Y1 X2 Y2 [--ms 800] [--hold-ms 250] [--steps 12]
  python3 wda_raw.py screenshot /path/out.png
  python3 wda_raw.py xml /path/tree.xml
"""
import argparse
import base64
import json
import os
import time
import urllib.request


def wda_base():
    cfg_path = os.path.expanduser("~/.local/share/iphone-use/config.json")
    port = 18100
    if os.path.exists(cfg_path):
        with open(cfg_path) as f:
            port = json.load(f).get("local_port", port)
    return f"http://127.0.0.1:{port}"


def session_id(base):
    st = json.loads(urllib.request.urlopen(f"{base}/status", timeout=15).read())
    sid = st.get("sessionId")
    if not sid:
        raise SystemExit("No active WDA sessionId in /status; run pua_ready first.")
    return sid


def post(base, path, body, timeout=60):
    req = urllib.request.Request(
        f"{base}{path}", data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    return urllib.request.urlopen(req, timeout=timeout).read()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["drag", "screenshot", "xml"])
    ap.add_argument("args", nargs="*")
    ap.add_argument("--ms", type=int, default=800, help="Total move duration in ms")
    ap.add_argument("--hold-ms", type=int, default=250, help="Pause before pointerUp to kill fling velocity")
    ap.add_argument("--steps", type=int, default=12, help="Intermediate move points")
    a = ap.parse_args()
    base = wda_base()
    sid = session_id(base)

    if a.cmd == "drag":
        x1, y1, x2, y2 = [int(v) for v in a.args[:4]]
        acts = [{"type": "pointerMove", "duration": 0, "x": x1, "y": y1},
                {"type": "pause", "duration": 80}]
        for i in range(1, a.steps + 1):
            acts.append({
                "type": "pointerMove",
                "duration": max(1, a.ms // a.steps),
                "x": int(x1 + (x2 - x1) * i / a.steps),
                "y": int(y1 + (y2 - y1) * i / a.steps),
            })
        if a.hold_ms:
            acts.append({"type": "pause", "duration": a.hold_ms})
        acts.append({"type": "pointerUp", "duration": 0})
        post(base, f"/session/{sid}/actions", {
            "actions": [{"type": "pointer", "id": "wda_raw_finger",
                         "parameters": {"pointerType": "touch"}, "actions": acts}]
        })
        time.sleep(0.5)
        print("drag done")
    elif a.cmd == "screenshot":
        out = a.args[0]
        r = json.loads(urllib.request.urlopen(f"{base}/session/{sid}/screenshot", timeout=30).read())
        with open(out, "wb") as f:
            f.write(base64.b64decode(r["value"]))
        print(out)
    elif a.cmd == "xml":
        out = a.args[0]
        r = json.loads(urllib.request.urlopen(f"{base}/session/{sid}/source?format=xml", timeout=30).read())
        with open(out, "w") as f:
            f.write(r["value"])
        print(out)


if __name__ == "__main__":
    main()
