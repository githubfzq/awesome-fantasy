#!/usr/bin/env python3
"""Operate a remote JupyterLab's terminals via Jupyter Server REST API + websocket.

Usage:
  python jupyterlab_terminal.py --base https://host --path /jobs/org/job --token TOKEN list
  python jupyterlab_terminal.py ... read 1            # dump terminal history buffer
  python jupyterlab_terminal.py ... run 'nvidia-smi' # run in a TEMP terminal, then delete it
  python jupyterlab_terminal.py ... delete 3

Notes:
- --path is the notebook-URL prefix minus /lab/... (API endpoints live under it, WITHOUT /lab).
- Token = the job's Jupyter password (platform REST job detail -> `password` field), NOT the platform Bearer token.
- aillmp: use /usr/bin/python3 to run this script (websocket-client mis-handsakes there; aiohttp works).
"""
import argparse
import asyncio
import json
import re
import ssl
import sys
import urllib.request

ANSI = re.compile(r"\x1b\[[0-9;?]*[a-zA-Z]|\x1b\][^\x07]*\x07|\x1b[@-Z\\-_]|\r")


def _ctx():
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return ctx


def api(base, path, token, method="GET", body=None):
    url = f"{base}{path}/api/terminals?token={token}"
    req = urllib.request.Request(url, data=body, method=method,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, context=_ctx(), timeout=30) as r:
        data = r.read()
    return json.loads(data) if data else None


def delete_terminal(base, path, token, name):
    req = urllib.request.Request(
        f"{base}{path}/api/terminals/{name}?token={token}", method="DELETE")
    with urllib.request.urlopen(req, context=_ctx(), timeout=30) as r:
        return r.status


async def _ws_collect(url, send_stdin=None, idle_timeout=8.0):
    import aiohttp
    out = []
    async with aiohttp.ClientSession() as sess:
        async with sess.ws_connect(url, ssl_context=_ctx()) as ws:
            if send_stdin is not None:
                await asyncio.sleep(2.0)  # drain initial buffer replay
                while True:
                    try:
                        await asyncio.wait_for(ws.receive(), timeout=1.5)
                    except asyncio.TimeoutError:
                        break
                await ws.send_json(["stdin", send_stdin])
            while True:
                try:
                    msg = await asyncio.wait_for(ws.receive(), timeout=idle_timeout)
                except asyncio.TimeoutError:
                    break
                if msg.type == aiohttp.WSMsgType.TEXT:
                    t, c = json.loads(msg.data)
                    if t == "stdout":
                        out.append(c)
                        if send_stdin is not None and "__DONE__" in c:
                            break
                elif msg.type in (aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.ERROR):
                    break
    return "".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--path", required=True)
    ap.add_argument("--token", required=True)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    p_read = sub.add_parser("read"); p_read.add_argument("name")
    p_run = sub.add_parser("run"); p_run.add_argument("command")
    p_del = sub.add_parser("delete"); p_del.add_argument("name")
    args = ap.parse_args()

    ws_base = f"{args.base.replace('https', 'wss')}{args.path}/terminals/websocket"

    if args.cmd == "list":
        print(json.dumps(api(args.base, args.path, args.token), indent=2))
    elif args.cmd == "read":
        text = asyncio.run(_ws_collect(f"{ws_base}/{args.name}?token={args.token}"))
        sys.stdout.write(ANSI.sub("", text))
    elif args.cmd == "run":
        term = api(args.base, args.path, args.token, method="POST", body=b"{}")
        name = term["name"]
        try:
            stdin = f"echo __BEGIN__\n{args.command}\necho __DONE__\n"
            text = asyncio.run(_ws_collect(f"{ws_base}/{name}?token={args.token}", send_stdin=stdin))
            s = text.find("__BEGIN__")
            print(ANSI.sub("", text[s:] if s >= 0 else text))
        finally:
            status = delete_terminal(args.base, args.path, args.token, name)
            print(f"[temp terminal {name} deleted, status {status}]", file=sys.stderr)
    elif args.cmd == "delete":
        print(f"delete status: {delete_terminal(args.base, args.path, args.token, args.name)}")


if __name__ == "__main__":
    main()
