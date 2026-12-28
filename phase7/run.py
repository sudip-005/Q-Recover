"""Run sealed inputs, one tool per child. Keep outputs private for later scoring."""

import argparse
import json
import multiprocessing
import resource
import subprocess
import sys
import time
import traceback
from pathlib import Path

from benchmark import compare
from benchmark.pilot import save
from phase4.data import PROJECT, isolated
from phase5.evaluate import evaluate
from phase6.catalog import make_index

from .fixtures import items, verified

MOUNTS = (
    "benchmark",
    "phase5",
    "phase6",
    "results/phase41/models",
    "results/phase6/frozen/model.json",
    "results/phase61/lock.json",
)


def launch(image, keys, folder, tool, other=None, *, profiler=None):
    if tool in ("baseline", "photorec", "whole"):
        compare.launch(
            image.resolve(),
            folder.resolve(),
            keys,
            "photorec" if tool == "whole" else tool,
            whole=tool == "whole",
            profiler=profiler,
        )
        return
    cmd = isolated(image, folder, keys)
    for part in ("phase7",) if tool == "raw" else MOUNTS:
        cmd += ["--ro-bind", str(PROJECT / part), "/" + part]
    if tool == "signed":
        cmd += ["--ro-bind", str(other.resolve()), "/trust"]
        args = ["phase6.signed_volume", "/volume.img", "/trust", "/out/files"]
    elif tool == "screen73":
        args = ["phase6.forensics", "/volume.img", "/out/files"]
    elif tool == "direct":
        cmd += [
            "--ro-bind",
            str(PROJECT / "phase7"),
            "/phase7",
            "--ro-bind",
            str(other.resolve()),
            "/reference",
        ]
        args = ["phase7.indexed", "/volume.img", "/reference", "/out/files"]
    elif tool == "raw":
        args = ["phase7.raw"]
    else:
        args = ["phase6.reader", "/volume.img", "/out/files"]
        if tool != "forensic":
            args.append("--legacy-warnings")
        if tool in ("deep", "forensic"):
            args.append("--deep")
        elif tool == "consensus":
            for k, path in enumerate(other):
                cmd += ["--ro-bind", str(path.resolve()), f"/read{k}"]
            args += ["--read-set", "/read0", "/read1"]
        elif tool in ("repeat", "index"):
            cmd += ["--ro-bind", str(other.resolve()), "/reference"]
            args += [
                "--compare-image" if tool == "repeat" else "--block-index",
                "/reference",
            ]
        elif tool != "review":
            raise ValueError("Unexpected tool")
    if profiler is not None:
        cmd += [
            "--ro-bind",
            str(profiler.resolve()),
            "/rss.py",
            sys.executable,
            "-B",
            "/rss.py",
        ]
    subprocess.run(
        cmd + [sys.executable, "-B", "-m", *args],
        check=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        timeout=180,
    )


def child(image, keys, folder, tool, other):
    start = time.monotonic()
    log = {"tool": tool}
    try:
        launch(image, keys, folder, tool, other)
    except (OSError, ValueError, subprocess.SubprocessError):
        log["failure"] = traceback.format_exc()
    log.update(
        seconds=time.monotonic() - start,
        peak_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
    )
    save(folder / "timing.json", log)


def measure(image, keys, folder, tool, other=None):
    folder.mkdir(parents=True, mode=0o700, exist_ok=False)
    process = multiprocessing.get_context("fork").Process(
        target=child, args=(image, keys, folder, tool, other)
    )
    process.start()
    process.join()
    if process.exitcode:
        save(
            folder / "timing.json",
            {"tool": tool, "failure": f"Exit {process.exitcode}"},
        )
    log = json.loads((folder / "timing.json").read_bytes())
    print(
        image.stem,
        tool,
        log.get("failure", round(log.get("seconds", 0), 3)),
        flush=True,
    )
    return log


def run(root, seal, out, mode):
    batch = list(items(root, seal))
    if mode == "solvers":
        evaluate([i for i in batch if i[-1]["case"] == "variable"], out, 1)
        return
    out.mkdir(parents=True, mode=0o700, exist_ok=False)
    controls = {
        g: (path, e["image_sha256"])
        for g, path, _, _, e in batch
        if e["case"] == "variable"
    }
    for group, image, keys, photos, e in batch:
        verified(image, e["image_sha256"])
        base = out / image.stem
        case = e["case"]
        if mode == "blind":
            for tool in (
                ("review",) if case == "copies" else ("review", "baseline", "photorec")
            ):
                measure(image, keys, base / tool, tool)
        elif case in ("single", "variable"):
            # A simulated inventory is mounted only in this separate diagnostic.
            catalog = out / (group + ".json")
            if not catalog.exists():
                catalog.write_bytes(
                    make_index([keys / (p["sha256"] + ".jpg") for p in photos])
                )
            measure(image, keys, base / "index", "index", catalog)
            if case == "single":
                ref, checksum = controls[group]
                verified(ref, checksum)
                measure(image, keys, base / "repeat", "repeat", ref)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("root", "seal", "out"):
        p.add_argument(key, type=Path)
    p.add_argument("mode", choices=["blind", "aided", "solvers"])
    run(**vars(p.parse_args()))
