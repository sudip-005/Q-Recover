"""Isolate one volume at a time, then verify every export against private originals."""

import argparse
import json
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from benchmark.photos import digest
from benchmark.pilot import save
from phase4.data import PROJECT, isolated, volumes
from phase4.evaluate import check
from phase4.prefix_eval import verify

from .fixtures import cohort
from .reader import MODELS, label, runs

LOCK = PROJECT / "results/phase5"


def run(job):
    item, out = job
    group, image, keys, _, e = item
    if digest(image.read_bytes()) != e["image_sha256"]:
        raise ValueError("Image changed")
    with TemporaryDirectory(dir=out) as name:
        folder = Path(name)
        cmd = isolated(image, folder, keys) + [
            "--ro-bind",
            str(PROJECT / "phase5"),
            "/phase5",
            "--ro-bind",
            str(MODELS.resolve()),
            "/models",
            sys.executable,
            "-B",
            "-m",
            "phase5.reader",
            "/volume.img",
            "/out/files",
            "--models",
            "/models",
            "--method",
            "all",
        ]
        subprocess.run(cmd, check=True, timeout=300, stdin=subprocess.DEVNULL)
        root = folder / "files"
        with np.load(root / "actions.npz", allow_pickle=False) as arrays:
            scores = digest(arrays["values"].tobytes())
        results = {}
        for config in runs():
            directory = root / label(config)
            if not (directory / "actions.npz").samefile(root / "actions.npz"):
                raise ValueError("Unpaired candidate or score arrays")
            row = check(item, directory, config[1])
            report = json.loads((directory / "report.json").read_text())
            if tuple(report[k] for k in ("regime", "method", "seed")) != config:
                raise ValueError("Unexpected run")
            logs = report["search"]
            if config[0] == "calls" and any(
                r["evaluations"] > report["limit"] for r in logs
            ):
                raise ValueError("Budget exceeded")
            row["scores"] = scores
            row["counts"].update(
                search_seconds=sum(r["seconds"] for r in logs),
                search_export_seconds=report["search_export_seconds"],
                evaluations=sum(r["evaluations"] for r in logs),
                trials=sum(r["trials"] for r in logs),
                cut=sum(r["cut"] for r in logs),
                headers=len(logs),
                ambiguous=sum(r["ambiguous"] for r in logs),
                withheld=sum("reason" in r for r in report["outputs"]),
                overrun_seconds=sum(
                    max(0, r["seconds"] - report["limit"] / 1000) for r in logs
                )
                if config[0] == "time"
                else 0,
            )
            row["outputs"] = report["outputs"]
            row["log"] = logs
            results[label(config)] = row
        if len({r["graph"] for r in results.values()}) != 1:
            raise ValueError("Candidates changed")
    save(out / (image.stem + ".json"), results)
    return group, e["case"], image.stem


def evaluate(items, out, jobs):
    verify(MODELS)
    if not items or len({i[1].stem for i in items}) != len(items):
        raise ValueError("Empty or repeated volume")
    out.mkdir(parents=True, mode=0o700, exist_ok=False)
    with ProcessPoolExecutor(jobs) as pool:
        rows = []
        for row in pool.map(run, [(item, out) for item in items]):
            rows.append(row)
            print(len(rows), *row, flush=True)
    save(out / "index.json", rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument(
        "--validation", type=Path, nargs=3, metavar=("PILOT", "B35", "DATA4")
    )
    g.add_argument("--fresh", type=Path)
    p.add_argument("--seal", type=Path, default=LOCK / "seal.json")
    p.add_argument("--jobs", type=int, default=3)
    a = p.parse_args()
    items = (
        volumes(*a.validation, "validation")
        if a.validation
        else cohort(a.fresh, a.seal)
    )
    evaluate(list(items), a.out, a.jobs)
