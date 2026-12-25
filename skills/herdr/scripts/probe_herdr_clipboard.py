#!/usr/bin/env python3
"""在隔离的 Herdr 会话里验证 pane 内 nvim 的 OSC 52 复制是否到达客户端。

用法:
    python3 probe_herdr_clipboard.py                    # 默认 nvim 0.12.6 + astronvim
    python3 probe_herdr_clipboard.py --nvim /opt/nvim-linux64/bin/nvim
    python3 probe_herdr_clipboard.py --keys g g y y     # 逐键发送（send-keys 不接受 "gg"）

输出:
    CONTROL: 控制用例（pane 内直接发 OSC 52）是否到达客户端 stdout
    OSC52 client payload: 解出来的文本
    screen contains payload: 该字节是否也出现在 pane 屏幕里（不应出现）

要点:
- 隔离会话的 XDG_CONFIG_HOME 会传进 pane，pane 命令里必须显式补回真实配置目录。
- herdr 客户端转发用 BEL 结尾，pane 内程序自己发的是 ST，正则两种都收。
- 匹配必须带 ESC 前缀，否则会被 shell 回显的命令原文命中（假阳性）。
"""
import argparse
import base64
import fcntl
import json
import os
import pty
import re
import select
import struct
import subprocess
import sys
import termios
import time

# OSC 52 写入：BEL 或 ST 收尾，且必须带 ESC 前缀
OSC52 = re.compile(rb"\x1b\]52;c;([A-Za-z0-9+/=]+)(?:\x07|\x1b\\)")


def herdr(session, *args, env):
    p = subprocess.run(["herdr", "--session", session, *args], env=env, capture_output=True, text=True)
    return p.stdout, p.stderr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--session", default="clipprobe")
    ap.add_argument("--nvim", default="/home/reese/.local/bin/nvim")
    ap.add_argument("--config", default="/home/reese/.config", help="真实 XDG_CONFIG_HOME")
    ap.add_argument("--appname", default="astronvim")
    ap.add_argument("--keys", nargs="+", default=["g", "g", "y", "y"])
    ap.add_argument("--text", default="HERDR_OLLAMA_42")
    ap.add_argument("--keep", action="store_true", help="结束后不清理会话")
    args = ap.parse_args()

    env = dict(os.environ)
    env["XDG_CONFIG_HOME"] = f"/tmp/herdrprobe-{args.session}"
    env["TERM"] = "xterm-256color"
    os.makedirs(f"{env['XDG_CONFIG_HOME']}/herdr", exist_ok=True)
    with open(f"{env['XDG_CONFIG_HOME']}/herdr/config.toml", "w") as f:
        f.write("[experimental]\nallow_nested = true\n")

    pid, fd = pty.fork()
    if pid == 0:
        os.execvpe("herdr", ["herdr", "--session", args.session], env)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 40, 120, 0, 0))
    time.sleep(2.0)

    buf = b""

    def pump(sec):
        nonlocal buf
        end = time.time() + sec
        while time.time() < end:
            if select.select([fd], [], [], 0.2)[0]:
                try:
                    d = os.read(fd, 65536)
                except OSError:
                    break
                if not d:
                    break
                buf += d

    pump(2.0)
    out, _ = herdr(args.session, "pane", "list", env=env)
    pane = json.loads(out)["result"]["panes"][0]["pane_id"]
    print("pane:", pane, "| SSH_CONNECTION:", bool(env.get("SSH_CONNECTION")))

    # 控制用例：pane 内直接发一条干净 OSC 52（命令文本里不含 52;c; 字面量）
    emitter = (
        "import sys,base64;"
        "sys.stdout.write(chr(27)+']'+'52;c;'+base64.b64encode(b'CONTROL_RAW_42').decode()+chr(7));"
        "sys.stdout.flush()"
    )
    before = len(buf)
    herdr(args.session, "pane", "run", pane, f"python3 -c {json.dumps(emitter)}", env=env)
    pump(4.0)
    m = OSC52.search(buf[before:])
    print("CONTROL: OSC52 reached client stdout:", bool(m),
          (base64.b64decode(m.group(1)) if m else b""))
    if not m:
        print("  -> 控制用例就失败，先排查客户端 stdout 抓取方式，不要怀疑 nvim")

    # nvim 复制
    target = "/tmp/herdr_probe_target.txt"
    with open(target, "w") as f:
        f.write(args.text + "\n")
    before = len(buf)
    herdr(
        args.session, "pane", "run", pane,
        f"cd /tmp && XDG_CONFIG_HOME={args.config} NVIM_APPNAME={args.appname} {args.nvim} {target}",
        env=env,
    )
    pump(14.0)
    before = len(buf)
    for k in args.keys:
        herdr(args.session, "pane", "send-keys", pane, k, env=env)
        time.sleep(0.35)
        pump(0.2)
    pump(4.0)
    seg = buf[before:]
    m = OSC52.search(seg)
    payload = base64.b64decode(m.group(1)) if m else None
    print("OSC52 client payload:", payload)

    screen, _ = herdr(args.session, "pane", "read", pane, "--source", "visible", "--lines", "12", env=env)
    print("screen contains OSC52 bytes:", bool(OSC52.search(screen.encode("utf8", "replace"))))

    if not args.keep:
        subprocess.run(["pkill", "-f", f"herdr --session {args.session}"], capture_output=True)
        subprocess.run(["rm", "-rf", env["XDG_CONFIG_HOME"], target], capture_output=True)
    return 0 if payload else 1


if __name__ == "__main__":
    sys.exit(main())
