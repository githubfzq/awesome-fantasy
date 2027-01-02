#!/usr/bin/env python3
"""Minimal MCP stdio client for the iphone_use server.

Usage:
  python3 mcp_call.py '[["pua_setup", {"action":"status"}]]' [timeout_s]

Launches ~/Public/Projects/iPhone-use/server/iphone_use.py over stdio, does
initialize + notifications/initialized, calls each [name, args] pair and
prints the de-texted result as JSON. Useful when the current Hermes session
has no pua_* tools loaded (new session or /reload-mcp loads them normally).
"""
import json, os, queue, subprocess, sys, threading, time

SERVER = os.environ.get(
    "IPHONE_USE_SERVER",
    os.path.expanduser("~/Public/Projects/iPhone-use/server/iphone_use.py"),
)


def rpc(calls, timeout=90):
    p = subprocess.Popen([sys.executable, SERVER], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL, text=True, bufsize=1)
    q = queue.Queue()

    def reader():
        for line in p.stdout:
            q.put(line)

    threading.Thread(target=reader, daemon=True).start()

    def send(obj):
        p.stdin.write(json.dumps(obj) + "\n")
        p.stdin.flush()

    def recv_resp(rid, deadline):
        while time.time() < deadline:
            try:
                line = q.get(timeout=max(0.1, deadline - time.time()))
            except queue.Empty:
                break
            line = line.strip()
            if not line:
                continue
            try:
                m = json.loads(line)
            except Exception:
                continue
            if m.get("id") == rid:
                return m
        return None

    send({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
        "protocolVersion": "2025-06-18", "capabilities": {},
        "clientInfo": {"name": "hermes-check", "version": "0.1"}}})
    recv_resp(1, time.time() + 10)
    send({"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}})
    out = []
    for i, (name, args) in enumerate(calls, start=2):
        send({"jsonrpc": "2.0", "id": i, "method": "tools/call",
              "params": {"name": name, "arguments": args}})
        m = recv_resp(i, time.time() + timeout)
        if m is None:
            out.append({"tool": name, "error": "timeout waiting for response"})
        else:
            out.append(m)
    p.terminate()
    try:
        p.wait(3)
    except Exception:
        p.kill()
    return out


def flatten(resp):
    if "error" in resp:
        return {"error": resp["error"]}
    r = resp.get("result", {})
    texts = []
    for c in r.get("content", []):
        if c.get("type") == "text":
            texts.append(c.get("text", ""))
        else:
            texts.append(f"[{c.get('type')}]")
    return {"isError": r.get("isError", False), "texts": texts, "structured": r.get("structuredContent")}


if __name__ == "__main__":
    payload = json.loads(sys.argv[1])
    res = rpc(payload, timeout=int(sys.argv[2]) if len(sys.argv) > 2 else 90)
    for resp in res:
        print(json.dumps(flatten(resp), ensure_ascii=False))
