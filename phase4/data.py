"""Offline supervision. Only this process has the private cluster maps."""

import argparse
import itertools
import json
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from benchmark.blind import sandbox
from benchmark.photos import digest
from benchmark.pilot import save
from benchmark.score import joins

from .fixtures import SPLITS, groups, pilot_groups, scattered, verify_groups
from .graph import BLOCK

PROJECT = Path(__file__).resolve().parents[1]


def volumes(pilot, previous, fresh, split):
    if split not in ("train", "validation", "fresh"):
        raise ValueError("Forbidden split")
    if split != "fresh":
        for i, g in enumerate(pilot_groups(pilot)):
            if g["split"] != split:
                continue
            for case in g["images"]:
                targets = [
                    {"clusters": row, "damaged": missing}
                    for row, missing in zip(
                        case["clusters"], case["missing"], strict=True
                    )
                ]
                yield (
                    f"flowers-{i}",
                    pilot / "inputs" / split / case["name"],
                    pilot / "private",
                    g["photos"],
                    dict(case, targets=targets),
                )
    root = fresh if split == "fresh" else previous
    for src, i, g in groups(root, SPLITS):
        if split != "fresh" and (i == 30) != (split == "validation"):
            continue
        for e in g["images"]:
            yield (
                f"{src}-{i}",
                root / "inputs" / src / e["name"],
                root / "private",
                g["photos"],
                e,
            )
        if split != "fresh":
            name = f"dev-{src}-{i}.json"
            blob = (fresh / "private" / name).read_bytes()
            if digest(blob) != json.loads((fresh / "seal.json").read_text())[name]:
                raise ValueError("Development manifest changed")
            e = json.loads(blob)
            yield (
                f"{src}-{i}",
                fresh / "development" / e["name"],
                root / "private",
                g["photos"],
                e,
            )


def labels(arr, targets):
    spans = {(int(a), int(n)): i for i, (a, n) in enumerate(arr["spans"])}
    if len(spans) != len(arr["spans"]):
        raise ValueError("Duplicate run")
    initial = set(map(tuple, arr["initial"]))
    edges = {tuple(e): k for k, e in enumerate(arr["edges"].T)}
    if len(edges) != arr["edges"].shape[1]:
        raise ValueError("Duplicate candidate")
    # Only exact, surviving physical runs are eligible for a supervised decision.
    y = np.zeros(len(edges), np.int8)
    counts = Counter()
    for t in targets:
        row = t["clusters"]
        lost = set(t["damaged"])
        counts["targets"] += 1
        counts["lost_header"] += int(0 in lost)
        for link in joins(row, lost):
            counts["joins"] += 1
            counts["initial"] += int(link in initial)
        cuts = (
            [0]
            + [
                i
                for i in range(1, len(row))
                if row[i] != row[i - 1] + 1 or (i in lost) != (i - 1 in lost)
            ]
            + [len(row)]
        )
        for z, (a, b) in enumerate(itertools.pairwise(cuts)):
            if a in lost:
                continue
            src = spans.get((row[a] * BLOCK, (b - a) * BLOCK))
            if b == len(row):
                kind = 2
            elif b in lost:
                kind = 3
            else:
                kind = 1
            dst = (
                src
                if kind != 1
                else spans.get((row[b] * BLOCK, (cuts[z + 2] - b) * BLOCK))
            )
            if (src, dst) not in edges:
                counts[("", "miss_join", "miss_end", "miss_missing")[kind]] += 1
                continue
            if kind == 1:
                counts["available"] += 1
            y[edges[src, dst]] = kind
    if counts["joins"] != counts["available"] + counts["miss_join"]:
        raise ValueError("Unaccounted join")
    return y, counts


def isolated(image, dest, keys):
    cmd = sandbox(image.resolve(), [keys.resolve()]) + [
        "--ro-bind",
        str(PROJECT / "baseline"),
        "/baseline",
        "--ro-bind",
        str(PROJECT / "phase4"),
        "/phase4",
        "--bind",
        str(dest.resolve()),
        "/out",
        "--setenv",
        "OPENBLAS_NUM_THREADS",
        "1",
        "--chdir",
        "/",
    ]
    return cmd


def extra_volumes(roots, folder, template):
    """Add difficult layouts from previously evaluated cohorts to training only."""
    for cohort, root in enumerate(roots):
        for src, i, g in groups(root, SPLITS):
            group = f"{src}-extra{cohort}-{i}"
            for e in g["images"]:
                if e["case"] in ("mixed_shuffle", "sector"):
                    yield (
                        group,
                        root / "inputs" / src / e["name"],
                        root / "private",
                        g["photos"],
                        e,
                    )
            entry = scattered(
                template, folder, root / "private", g["photos"], f"development/{group}"
            )
            yield group, folder / entry["name"], root / "private", g["photos"], entry


def prepare(pilot, previous, fresh, out, split, jobs=4, augment=(), context=False):
    if split not in ("train", "validation"):
        raise ValueError("Keep evaluation data outside training")
    folder = out / split
    folder.mkdir(parents=True, exist_ok=False)
    if any(root.resolve() == fresh.resolve() for root in (previous, *augment)):
        raise ValueError("Refusing fresh cohort")
    verify_groups(
        pilot_groups(pilot)
        + [g for root in (previous, *augment) for _, _, g in groups(root, SPLITS)]
    )

    def one(item):
        group, image, keys, _photos, e = item
        if digest(image.read_bytes()) != e["image_sha256"]:
            raise ValueError("Wrong input")
        dest = folder / image.stem
        dest.mkdir()
        subprocess.run(
            isolated(image, dest, keys)
            + [
                sys.executable,
                "-B",
                "-m",
                "phase4.context" if context else "phase4.graph",
                "/volume.img",
                "/out/graph.npz",
            ],
            check=True,
            timeout=90,
        )
        with np.load(dest / "graph.npz", allow_pickle=False) as f:
            g = dict(f)
        y, counts = labels(g, e["targets"])
        np.save(dest / "labels.npy", y, allow_pickle=False)
        return {
            "name": image.stem,
            "group": group,
            # Private provenance is written after inference, never into the graph.
            "subjects": [[p["sha256"], p["pixel_hash"], p["dhash"]] for p in _photos],
            "case": e["case"],
            "nodes": len(g["x"]),
            "actions": len(y),
            "graph": digest((dest / "graph.npz").read_bytes()),
            "labels": digest((dest / "labels.npy").read_bytes()),
            "counts": dict(counts),
        }

    with TemporaryDirectory(dir=out) as scratch, ThreadPoolExecutor(jobs) as pool:
        rows = list(pool.map(one, volumes(pilot, previous, fresh, split)))
        if split == "train":
            rows.extend(
                pool.map(
                    one,
                    extra_volumes(augment, Path(scratch), fresh / "private/blank.img"),
                )
            )
    save(folder / "index.json", rows)
    for category in ("flowers", "pets", "imagenette"):
        print(
            split,
            category,
            sum(
                (Counter(r["counts"]) for r in rows if r["group"].startswith(category)),
                Counter(),
            ),
            flush=True,
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("pilot", "previous", "fresh", "out"):
        p.add_argument(name, type=Path)
    p.add_argument("--augment", nargs="+", type=Path, default=[])
    p.add_argument("--context", action="store_true")
    a = p.parse_args()
    for split in ("train", "validation"):
        prepare(
            a.pilot,
            a.previous,
            a.fresh,
            a.out,
            split,
            augment=a.augment,
            context=a.context,
        )
