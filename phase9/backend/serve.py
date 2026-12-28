"""Loopback-only Studio for live simulations. Never opens a user-supplied path."""

import argparse
import hmac
import os
import secrets
import subprocess
import sys
import threading
import webbrowser
from contextlib import suppress
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory

from ..build import encode, inputs, render
from .engine import LEVELS, MAX_UPLOAD, NAMES, Volume, sample


def worker():
    index, count, mode, level = sys.argv[2:]
    data = (
        sys.stdin.buffer.read(MAX_UPLOAD + 1)
        if index == "custom"
        else sample(int(index))
    )
    with TemporaryDirectory() as tmp:
        v = Volume(Path(tmp))
        result = v.simulate(data, int(count), mode, int(level))
        print(encode(result))


class Site(BaseHTTPRequestHandler):
    def handle(self):
        # A changed slider or cancelled playback disconnects the previous request.
        with suppress(BrokenPipeError, ConnectionResetError):
            super().handle()

    def log_message(self, *args):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(20)

    def reply(self, code, body, mime="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(body)

    def host_ok(self):
        return self.headers.get("Host") == self.server.authority

    def do_GET(self):
        if not self.host_ok() or self.path != "/":
            return self.reply(404, b"{}")
        self.reply(200, self.server.page, "text/html")

    def do_POST(self):
        if (
            not self.host_ok()
            or self.headers.get("Origin") != "http://" + self.server.authority
            or not hmac.compare_digest(
                self.headers.get("X-Studio-Key", "").encode(), self.server.key.encode()
            )
        ):
            return self.reply(403, b"{}")
        try:
            prefix, job = self.path.rsplit("/", 1)
            index, count, mode, level = job.split("-")
            n = int(self.headers.get("Content-Length", "0"))
            if (
                prefix != "/trial"
                or not count.isdigit()
                or not 1 <= int(count) <= 8
                or not level.isdigit()
                or mode not in LEVELS
                or int(level) not in LEVELS[mode]
                or self.headers.get("Transfer-Encoding")
                or len(self.headers.get_all("Content-Length", [])) > 1
                or not (
                    (index == "custom" and 8 * 4096 <= n <= MAX_UPLOAD)
                    or (index in ("0", "1", "2") and n == 0)
                )
            ):
                raise ValueError()
        except ValueError:
            return self.reply(400, b"{}")
        if not self.server.slot.acquire(timeout=5):
            return self.reply(429, b"{}")
        try:
            content = self.rfile.read(n)
            if len(content) != n:
                return self.reply(400, b"{}")
            # Parent removes temporary data even if the worker times out.
            with TemporaryDirectory() as scratch:
                proc = subprocess.run(
                    [
                        sys.executable,
                        "-m",
                        "phase9.serve",
                        "--worker",
                        index,
                        count,
                        mode,
                        level,
                    ],
                    check=False,
                    input=content,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    timeout=45,
                    env={
                        **os.environ,
                        "TMPDIR": scratch,
                        "TEMP": scratch,
                        "TMP": scratch,
                        "OPENBLAS_NUM_THREADS": "1",
                        "OMP_NUM_THREADS": "1",
                    },
                )
            if proc.returncode:
                return self.reply(422, b"{}")
            self.reply(200, proc.stdout)
        except subprocess.TimeoutExpired:
            self.reply(504, b"{}")
        finally:
            self.server.slot.release()


def site(port):
    with TemporaryDirectory() as tmp:
        v = Volume(Path(tmp))
        key = secrets.token_hex(24)
        data = inputs(v, [sample(i) for i in range(len(NAMES))], key)
        page = render(data).encode()
    server = ThreadingHTTPServer(("127.0.0.1", port), Site)
    server.authority = f"127.0.0.1:{server.server_port}"
    server.page = page
    server.key = key
    server.slot = threading.BoundedSemaphore(2)
    return server


def main():
    if sys.argv[1:2] == ["--worker"]:
        worker()
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--port", type=int, default=8090)
        parser.add_argument(
            "--open",
            action=argparse.BooleanOptionalAction,
            help="Launch the default browser",
        )
        args = parser.parse_args()
        with site(args.port) as server:
            url = f"http://{server.authority}/"
            print(f"Open {url}", flush=True)
            if args.open:
                webbrowser.open(url)
            with suppress(KeyboardInterrupt):
                server.serve_forever()


if __name__ == "__main__":
    main()
