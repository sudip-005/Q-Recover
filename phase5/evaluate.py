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
from .reader import CALLS, MILLISECONDS, MODELS, PINNED, label, runs

LOCK = PROJECT / "results/phase5"


def validate_report(report, config):
    regime, method, _seed = config
    if tuple(report[k] for k in ("regime", "method", "seed")) != config:
        raise ValueError("Unexpected run")
    if report.get("checkpoints") != PINNED or report.get("policy") != "beam-512-v1":
        raise ValueError("Unexpected scorer or acceptance policy")
    limit = {"time": MILLISECONDS, "calls": CALLS, "reference": None}[regime]
    if report["limit"] != limit:
        raise ValueError("Unexpected budget")
    logs = report["search"]
    if method == "phase42":
        if logs:
            raise ValueError("Reference should not report capped search")
        return
    outputs = {r["header"]: r["status"] for r in report["outputs"]}
    if (
        len(logs) != len(outputs)
        or len(outputs) != len(report["outputs"])
        or {r["header"]: r["status"] for r in logs} != outputs
    ):
        raise ValueError("Missing or duplicate search log")
    for r in logs:
        if (
            type(r["evaluations"]) is not int
            or r["evaluations"] < 0
            or (regime == "calls" and r["evaluations"] > CALLS)
        ):
            raise ValueError("Invalid evaluation count")
        if r["status"] == "complete" and (
            r["ambiguous"]
            or r["score"] is None
            or (method == "beam" and regime == "calls" and r["cut"])
        ):
            raise ValueError("Unsupported complete claim")


def run(job):
    item, out, single = job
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
            "beam" if single else "all",
        ]
        subprocess.run(cmd, check=True, timeout=300, stdin=subprocess.DEVNULL)
        root = folder / "files"
        with np.load(root / "actions.npz", allow_pickle=False) as arrays:
            scores = digest(arrays["values"].tobytes())
        results = {}
        for config in [("calls", "beam", 42)] if single else runs():
            directory = root if single else root / label(config)
            if not (directory / "actions.npz").samefile(root / "actions.npz"):
                raise ValueError("Unpaired candidate or score arrays")
            row = check(item, directory, config[1])
            report = json.loads((directory / "report.json").read_text())
            validate_report(report, config)
            logs = report["search"]
            row["policy"] = report["policy"]
            row["counts"]["confirmation_seconds"] = report["confirmation_seconds"]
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


def evaluate(items, out, jobs, *, single=False):
    verify(MODELS)
    if not items or len({i[1].stem for i in items}) != len(items):
        raise ValueError("Empty or repeated volume")
    out.mkdir(parents=True, mode=0o700, exist_ok=False)
    with ProcessPoolExecutor(jobs) as pool:
        rows = []
        for row in pool.map(run, [(item, out, single) for item in items]):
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
    g.add_argument("--confirmation", type=Path)
    p.add_argument("--seal", type=Path)
    p.add_argument("--jobs", type=int, default=3)
    a = p.parse_args()
    if a.validation:
        items = volumes(*a.validation, "validation")
    else:
        sealed = (
            LOCK.parent / "phase51/confirmation.json"
            if a.confirmation
            else LOCK / "seal.json"
        )
        items = cohort(
            a.fresh or a.confirmation,
            a.seal or sealed,
            confirmation=bool(a.confirmation),
        )
    evaluate(list(items), a.out, a.jobs, single=bool(a.confirmation))
