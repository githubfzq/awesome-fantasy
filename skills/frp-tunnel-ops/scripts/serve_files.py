#!/usr/bin/env python3
"""Serve a directory of files over HTTP with Range/resume support and a secret URL path.

Usage:
    python3 serve_files.py <dir> <port> <token>

URLs:
    http://<host>:<port>/<token>/              -> index page (list of files)
    http://<host>:<port>/<token>/<filename>    -> download (Range supported)

Logs each request (IP, file, bytes sent, Range) to stdout.
"""
import html
import os
import re
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote

ROOT = os.path.abspath(sys.argv[1])
PORT = int(sys.argv[2])
TOKEN = sys.argv[3]
RANGE_RE = re.compile(r"bytes=(\d*)-(\d*)")


def list_files():
    out = []
    for name in sorted(os.listdir(ROOT)):
        p = os.path.join(ROOT, name)
        if os.path.isfile(p):
            out.append((name, os.path.getsize(p)))
    return out


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _route(self):
        path = unquote(self.path)
        prefix = "/" + TOKEN
        if path in (prefix, prefix + "/"):
            return "index", None
        if path.startswith(prefix + "/"):
            name = path[len(prefix) + 1:]
            if name and "/" not in name and name not in (".", ".."):
                fp = os.path.join(ROOT, name)
                if os.path.isfile(fp):
                    return "file", fp
        return "bad", None

    def _send_index(self):
        rows = []
        for name, size in list_files():
            rows.append(
                '<li><a href="/%s/%s">%s</a> — %s bytes</li>'
                % (TOKEN, html.escape(name), html.escape(name), f"{size:,}")
            )
        body = (
            "<html><head><meta charset='utf-8'><title>file index</title></head>"
            "<body><h1>file index</h1><ul>" + "".join(rows) + "</ul></body></html>"
        ).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _serve_file(self, fp):
        size = os.path.getsize(fp)
        name = os.path.basename(fp)
        start, end = 0, size - 1
        rng = self.headers.get("Range")
        if rng:
            m = RANGE_RE.match(rng)
            if m and (m.group(1) or m.group(2)):
                if m.group(1):
                    start = int(m.group(1))
                    if m.group(2):
                        end = int(m.group(2))
                else:  # bytes=-N : last N bytes
                    start = max(0, size - int(m.group(2)))
                start, end = min(start, size - 1), min(end, size - 1)
        partial = rng is not None
        length = end - start + 1
        if start > end or (not partial and size == 0):
            self.send_error(416)
            return
        self.send_response(206 if partial else 200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Disposition", 'attachment; filename="%s"' % name)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(length))
        if partial:
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))
        self.end_headers()
        if self.command == "HEAD":
            return
        sent = 0
        try:
            with open(fp, "rb") as f:
                f.seek(start)
                while sent < length:
                    chunk = f.read(min(1024 * 1024, length - sent))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    sent += len(chunk)
        except (BrokenPipeError, ConnectionResetError):
            pass
        print(
            "[%s] %s %s range=%s sent=%d/%d total=%d"
            % (time.strftime("%F %T"), self.client_address[0], name, rng or "-", sent, length, size),
            flush=True,
        )

    def do_GET(self):
        kind, fp = self._route()
        if kind == "index":
            self._send_index()
        elif kind == "file":
            self._serve_file(fp)
        else:
            self.send_error(404)

    def do_HEAD(self):
        kind, fp = self._route()
        if kind == "index":
            self._send_index()
        elif kind == "file":
            self._serve_file(fp)
        else:
            self.send_error(404)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    n = len(list_files())
    print("serving %s (%d files) on port %d, path /%s/" % (ROOT, n, PORT, TOKEN), flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
