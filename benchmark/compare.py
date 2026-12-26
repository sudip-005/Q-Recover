"""Run blind engines before inspecting the evaluator manifest."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .blind import sandbox

OPTIONS = "partition_none,fileopt,everything,disable,jpg,enable,freespace,search"


def launch(image, dest, keys, engine, *, profiler=None, whole=False):
    if engine == "photorec":
        dest = dest / "photorec"
        dest.mkdir()
    cmd = sandbox(image, [keys]) + ["--bind", str(dest), "/out"]
    prefix = []
    if profiler is not None:
        cmd += ["--ro-bind", str(profiler.resolve()), "/rss.py"]
        prefix = [sys.executable, "-B", "/rss.py"]
    if engine == "baseline":
        src = Path(__file__).resolve().parents[1] / "baseline"
        for name in ("__init__.py", "__main__.py", "carve.py", "decoder.so"):
            cmd += ["--ro-bind", str(src / name), "/baseline/" + name]
        cmd += [
            "--chdir",
            "/",
            *prefix,
            sys.executable,
            "-B",
            "-m",
            "baseline",
            "/volume.img",
            "/out/qrecover",
        ]
    else:
        exe = shutil.which("photorec")
        if not exe:
            raise FileNotFoundError("Install the testdisk package for PhotoRec")
        cmd += [
            "--chdir",
            "/out",
            "--ro-bind",
            exe,
            "/photorec",
            "--setenv",
            "TERM",
            "xterm",
        ]
        # Optional local ntfs-3g and ext2fs runtimes for non-system installs.
        for lib in ("libntfs-3g.so.89", "libext2fs.so.2"):
            for folder in os.environ.get("LD_LIBRARY_PATH", "").split(os.pathsep):
                path = Path(folder) / lib
                if folder and path.is_file():
                    cmd += ["--ro-bind", str(path.resolve()), "/deps/" + lib]
                    break
        cmd += [
            "--setenv",
            "LD_LIBRARY_PATH",
            "/deps",
            *prefix,
            "/photorec",
            "/d",
            "pr",
            "/cmd",
            "/volume.img",
            OPTIONS.replace("freespace", "wholespace") if whole else OPTIONS,
        ]
    start = time.monotonic()
    subprocess.run(
        cmd,
        check=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        timeout=150,
    )
    return time.monotonic() - start


def run(root, out, split, jobs=1):
    inputs = sorted((root / "inputs" / split).glob("*.img"))
    if not inputs:
        raise ValueError("No input volumes")
    out.mkdir(parents=True, exist_ok=False)

    def process(image):
        dest = out / image.stem
        dest.mkdir()
        times = {}
        for engine in ("baseline", "photorec"):
            times[engine] = launch(image, dest, root / "private", engine)
        (dest / "timings.json").write_text(json.dumps(times))
        return image.name, times

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for name, times in pool.map(process, inputs):
            print(name, times, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pilot", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--split", choices=("train", "validation"), default="train")
    parser.add_argument("--jobs", type=int, choices=range(1, 9), default=1)
    args = parser.parse_args()
    run(args.pilot.resolve(), args.output.resolve(), args.split, args.jobs)
