"""Ephemeral loopback-only, capability URL. Only per-frame notes are writable."""

import contextlib
import hashlib
import http.client
import http.server
import json
import os
import re
import secrets
import tempfile
import time

from director import annotate, review
from platform_support import launch_lock, spawn_server
from studio import HOME, asset, database, job, snapshot

state = HOME / ".desk"
host = "127.0.0.1"


def identity():
    info = HOME.stat()
    return hashlib.sha256(
        f"suva:{(HOME / 'VERSION').read_text()}:{HOME}:{info.st_dev}:{info.st_ino}".encode()
    ).hexdigest()


def saved():
    if state.is_symlink() or not state.is_file():
        return
    try:
        port, token, owner = state.read_text().split()
        if (
            owner == identity()
            and re.fullmatch("[a-f0-9]{40}", token)
            and 1024 <= int(port) <= 65535
        ):
            return int(port), token
    except (ValueError, OSError):
        pass


types = {
    "preview.mp4": "video/mp4",
    "export.mp4": "video/mp4",
    "captions.srt": "application/x-subrip",
    "check.jpg": "image/jpeg",
}


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        server = self.server
        match = re.fullmatch(server.prefix + r"notes(?:/(\d+))?", self.path)
        addr = f"{host}:{server.server_port}"
        if (
            not match
            or identity() != server.owner
            or self.headers.get("Host") != addr
            or self.headers.get("Origin") != "http://" + addr
            or self.headers.get_content_type() != "application/json"
        ):
            self.send_error(403)
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= 16384:
                self.send_error(413)
                return
            result = annotate(match[1], json.loads(self.rfile.read(length)))
        except (ValueError, OverflowError) as error:
            result = {"error": str(error)}
        self.respond(json.dumps(result).encode(), "application/json")

    def respond(self, data, mime):
        self.send_response(200)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data:; script-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'",
        )
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        try:
            self.route()
        except (BrokenPipeError, ConnectionResetError):
            pass
        except (OSError, ValueError, KeyError):
            self.send_error(404)

    def route(self):
        server = self.server
        if (
            identity() != server.owner
            or self.headers.get("Host") != f"{host}:{server.server_port}"
            or not self.path.startswith(server.prefix)
        ):
            self.send_error(404)
            return
        server.last = time.monotonic()
        path = self.path[len(server.prefix) :]
        static = {
            "": ("index.html", "text/html"),
            "style.css": ("style.css", "text/css"),
            "app.js": ("app.js", "text/javascript"),
        }
        if path in static:
            name, mime = static[path]
            p = HOME / name
            if p.is_symlink() or p.stat().st_nlink != 1:
                raise ValueError()
            return self.respond(p.read_bytes(), mime)
        if path == "state":
            return self.respond(
                json.dumps(snapshot(True), ensure_ascii=False).encode(), "application/json"
            )
        if path == "ping":
            return self.respond(b"ok", "text/plain")
        match = re.fullmatch(r"review/(\d+)", path)
        if match:
            with database() as db:
                j = job(db, int(match[1]))
            if j["status"] != "done":
                raise ValueError()
            return self.respond(
                json.dumps(review(j), ensure_ascii=False).encode(), "application/json"
            )
        number, name = path.split("/", 1)
        if not number.isdigit() or name not in types:
            self.send_error(404)
            return
        with database() as db:
            row = job(db, int(number))
        if row["status"] != "done" or name not in json.loads(row["result"])["files"]:
            self.send_error(404)
            return
        file = asset(number, name)
        size = file.stat().st_size
        first, last = 0, size - 1
        header = self.headers.get("Range")
        if header:
            match = re.fullmatch(r"bytes=(\d*)-(\d*)", header)
            if not match or not any(match.groups()):
                self.send_error(416)
                return
            if match[1]:
                first = int(match[1])
                last = min(last, int(match[2] or last))
            else:
                first = max(0, size - int(match[2]))
            if first > last:
                self.send_error(416)
                return
        with file.open("rb") as f:
            self.send_response(206 if header else 200)
            if header:
                self.send_header("Content-Range", f"bytes {first}-{last}/{size}")
            self.send_header("Content-Type", types[name])
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(last - first + 1))
            self.end_headers()
            if self.command == "HEAD":
                return
            f.seek(first)
            left = last - first + 1
            while left:
                chunk = f.read(min(left, 262144))
                if not chunk:
                    return
                self.wfile.write(chunk)
                left -= len(chunk)


def current():
    address = saved()
    if not address:
        return
    port, token = address
    try:
        with contextlib.closing(http.client.HTTPConnection(host, int(port), timeout=0.6)) as c:
            c.request("GET", f"/{token}/ping")
            if c.getresponse().read(3) == b"ok":
                return f"http://{host}:{port}/{token}/"
    except (OSError, ValueError, http.client.HTTPException):
        return


def launch():
    with launch_lock():
        url = current()
        if url:
            return url
        p = spawn_server()
        # Slow cold starts can exceed three seconds on a new installation.
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            time.sleep(0.05)
            url = current()
            if url:
                return url
            if p.poll() is not None:
                break
        raise RuntimeError("无法启动本机预览")


def serve():
    owner = identity()
    port, token = saved() or (0, secrets.token_hex(20))
    try:
        server = http.server.ThreadingHTTPServer((host, port), Handler)
    except OSError:
        server = http.server.ThreadingHTTPServer((host, 0), Handler)
        token = secrets.token_hex(20)
    with server as s:
        s.owner = owner
        s.prefix = "/" + token + "/"
        s.last = time.monotonic()
        s.timeout = 3
        with tempfile.NamedTemporaryFile("w", dir=HOME, delete=False) as f:
            f.write(f"{s.server_port} {token} {owner}")
        os.replace(f.name, state)
        while time.monotonic() - s.last < 3600 and HOME.exists() and identity() == owner:
            s.handle_request()
