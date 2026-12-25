"""Paired evaluation in read-only sandboxes using shared blind graphs."""

import argparse
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from benchmark.photos import digest
from benchmark.pilot import save

from .data import isolated, volumes
from .evaluate import check, summary
from .fixtures import groups
from .holdout import cohort
from .prefix_reader import COMPARISON

REFERENCE = Path("results/phase4/models")
TIMEOUT = 150


def one(item, models, out):
    _, image, keys, _, e = item
    if digest(image.read_bytes()) != e["image_sha256"]:
        raise ValueError("Input changed")
    folder = out / image.stem
    folder.mkdir()
    cmd = isolated(image, folder, keys) + [
        "--ro-bind",
        str(models.resolve()),
        "/models",
        "--ro-bind",
        str(REFERENCE.resolve()),
        "/reference",
        sys.executable,
        "-B",
        "-m",
        "phase4.prefix_reader",
        "/volume.img",
        "/out",
        "--method",
        "all",
        "--models",
        "/models",
        "--reference",
        "/reference",
    ]
    subprocess.run(cmd, timeout=TIMEOUT, check=True, stdin=subprocess.DEVNULL)
    return image.stem


def results(items, out):
    records = {m: [] for m in COMPARISON}
    for item in items:
        hashes = set()
        for m in COMPARISON:
            folder = out / item[1].stem / m / "volume/files"
            row = check(item, folder, m)
            hashes.add(row["graph"])
            records[m].append(row)
        if len(hashes) != 1:
            raise ValueError("Inconsistent candidate graph")
    save(out / "records.json", records)
    for m, rows in records.items():
        print(m, summary(rows), flush=True)


def verify(models):
    path = models.parent
    lock = json.loads((path / "lock.json").read_text())
    for ref, d in (("models", models), ("reference", REFERENCE)):
        if {p.name: digest(p.read_bytes()) for p in d.iterdir()} != lock[ref]:
            raise ValueError("Weights changed")
    if digest((path / "seal.json").read_bytes()) != lock["seal"]:
        raise ValueError("Evaluation manifest changed")


def transfer(root):
    """Previously evaluated Caltech groups only. No reserve or Phase 7 inputs."""
    for src, i, g in groups(root, ("caltech",)):
        for entry in g["images"]:
            yield (
                f"{src}-{i}",
                root / "inputs" / src / entry["name"],
                root / "private",
                g["photos"],
                entry,
            )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("models", type=Path)
    p.add_argument("out", type=Path)
    choice = p.add_mutually_exclusive_group(required=True)
    choice.add_argument(
        "--validation", nargs=3, type=Path, metavar=("PILOT", "PREVIOUS", "DATA4")
    )
    choice.add_argument("--holdout", type=Path)
    choice.add_argument("--transfer", type=Path)
    p.add_argument("--score-only", action="store_true")
    p.add_argument("--jobs", default=4, type=int)
    a = p.parse_args()
    if a.holdout:
        verify(a.models)
        items = list(cohort(a.holdout, a.models.parent / "seal.json"))
    elif a.transfer:
        verify(a.models)
        items = list(transfer(a.transfer))
    else:
        items = list(volumes(*a.validation, "validation"))
    if not a.score_only:
        a.out.mkdir(parents=True, exist_ok=False)
        with ThreadPoolExecutor(a.jobs) as pool:
            for i, _ in enumerate(
                pool.map(lambda item: one(item, a.models, a.out), items), 1
            ):
                if i % 10 == 0:
                    print(i, len(items), flush=True)
    results(items, a.out)
