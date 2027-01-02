#!/usr/bin/env python3
"""Same-session cua-driver targeted-wheel scroll helper.

Why this exists: the targeted wheel form of `scroll` (x, y) requires a
screenshot frame registered by `get_window_state` in the SAME MCP
session. One-shot `cua-driver call` invocations each get their own
session and fail with `screenshot_context_missing` (reason
`other_session` when another client's session — e.g. the Hermes
`computer_use` plugin — owns the window). The plugin's own scroll only
sends the keystroke route, which in chat/list apps triggers the app's
arrow-key navigation instead of scrolling.

Usage:
    python3 mcp_scroll.py <pid> <window_id> [steps=1] [direction=up] [amount=8] [x=900] [y=400]

x, y are window-local screenshot pixels of the get_window_state frame
(e.g. the centre of the message list). Screenshots land at
/tmp/cua_scroll_<n>.png for vision reading.
"""
import json
import os
import queue
import subprocess
import sys
import threading
import time

if len(sys.argv) < 3:
    print(__doc__)
    sys.exit(1)

PID = int(sys.argv[1])
WIN = int(sys.argv[2])
STEPS = int(sys.argv[3]) if len(sys.argv) > 3 else 1
DIRECTION = sys.argv[4] if len(sys.argv) > 4 else "up"
AMOUNT = int(sys.argv[5]) if len(sys.argv) > 5 else 8
X = float(sys.argv[6]) if len(sys.argv) > 6 else 900.0
Y = float(sys.argv[7]) if len(sys.argv) > 7 else 400.0

proc = subprocess.Popen(
    ["cua-driver", "mcp"],
    stdin=subprocess.PIPE,
    stdout=subprocess.PIPE,
    stderr=subprocess.DEVNULL,
    text=True,
    bufsize=1,
)
lines = queue.Queue()
threading.Thread(target=lambda: [lines.put(l.strip()) for l in proc.stdout], daemon=True).start()

_id = [0]


def rpc(method, params=None, notify=False):
    _id[0] += 1
    msg = {"jsonrpc": "2.0", "method": method, "params": params or {}}
    if not notify:
        msg["id"] = _id[0]
    proc.stdin.write(json.dumps(msg) + "\n")
    proc.stdin.flush()
    if notify:
        return None
    while True:
        line = lines.get(timeout=90)
        if not line:
            continue
        try:
            data = json.loads(line)
        except json.JSONDecodeError:
            continue
        if data.get("id") == _id[0]:
            return data


rpc("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                   "clientInfo": {"name": "cua-scroll-helper", "version": "0.1"}})
rpc("notifications/initialized", {}, notify=True)


def tool(name, args):
    r = rpc("tools/call", {"name": name, "arguments": args})
    res = r.get("result", {})
    text = "".join(c.get("text", "") for c in res.get("content", []) if c.get("type") == "text")
    return {"isError": res.get("isError"), "text": text}


# Initial read MUST include the screenshot so the frame registers.
r0 = tool("get_window_state", {"pid": PID, "window_id": WIN,
                               "screenshot_out_file": "/tmp/cua_scroll_0.png"})
print("read0 err=", r0["isError"], r0["text"][:120].replace("\n", " "))

for i in range(1, STEPS + 1):
    r = tool("scroll", {"pid": PID, "window_id": WIN, "direction": DIRECTION,
                       "amount": AMOUNT, "x": X, "y": Y})
    print(f"scroll{i}:", r["text"][:200].replace("\n", " "))
    time.sleep(1.0)
    shot = f"/tmp/cua_scroll_{i}.png"
    r2 = tool("get_window_state", {"pid": PID, "window_id": WIN,
                                   "screenshot_out_file": shot})
    print(f"shot{i}:", shot, "exists=", os.path.exists(shot))

proc.terminate()
