"""Windows CI. Start the same CMD a user opens and inspect a live recovery."""

import json
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import Request, urlopen


def check(folder):
    with tempfile.TemporaryFile(mode="w+b") as log:
        proc = subprocess.Popen(
            ["cmd.exe", "/d", "/c", r"phase9\run.cmd", "--port", "0", "--no-open"],
            cwd=folder,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        url = None
        try:
            for _ in range(180):
                time.sleep(1)
                log.seek(0)
                lines = log.read().decode(errors="replace").splitlines()
                url = next(
                    (s[5:] for s in lines if s.startswith("Open http://127.0.0.1:")),
                    None,
                )
                if url:
                    break
                if proc.poll() is not None:
                    raise RuntimeError("\n".join(lines[-25:]))
            else:
                raise TimeoutError("Studio launch timed out")
            with urlopen(url, timeout=15) as page:
                html = page.read().decode()
            data, _ = json.JSONDecoder().raw_decode(html.split("const DATA=", 1)[1])
            req = Request(
                url + "trial/0-4-flip-1",
                data=b"",
                headers={
                    "Origin": url.rstrip("/"),
                    "X-Studio-Key": data["token"],
                },
            )
            with urlopen(req, timeout=60) as response:
                trial = json.load(response)
            assert trial["proof"]["status"] == "verified_repair"
            assert trial["proof"]["restored"] == trial["original"] != trial["payload"]
            print(f"Studio ready in {folder}. Signed repair verified.")
        finally:
            if proc.poll() is None:
                subprocess.run(
                    ["taskkill", "/PID", str(proc.pid), "/T", "/F"], check=False
                )
                proc.wait(timeout=10)
            if url:
                port = int(url.rstrip("/").rsplit(":", 1)[1])
                with socket.socket() as probe:
                    probe.settimeout(2)
                    assert probe.connect_ex(("127.0.0.1", port)) != 0, (
                        "Server still running"
                    )


if __name__ == "__main__":
    check(Path(sys.argv[1]))
