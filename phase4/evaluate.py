"""Pair isolated readers on identical images and score their outputs offline."""

import argparse
import json
import random
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from benchmark.photos import digest
from benchmark.pilot import save
from benchmark.score import verify_copy
from benchmark.volume import allocated, bitmap

from .data import isolated, labels, volumes
from .graph import BLOCK
from .scoring import METHODS, ranking

ALL = ("baseline", *METHODS)
TIMEOUT = 150


def one(job):
    item, method, models, out = job
    _group, image, keys, _photos, _e = item
    dest = out / method / image.stem
    dest.mkdir(parents=True, exist_ok=False)
    cmd = isolated(image, dest, keys) + [
        "--ro-bind",
        str(models.resolve()),
        "/weights",
        sys.executable,
        "-B",
        "-m",
        "phase4.reader",
        "/volume.img",
        "/out/files",
        "--method",
        method,
        "--models",
        "/weights",
    ]
    subprocess.run(cmd, timeout=TIMEOUT, check=True, stdin=subprocess.DEVNULL)
    return method, image.stem


def check(item, folder, method):
    group, image, keys, photos, e = item
    raw = image.read_bytes()
    bits = bitmap(image)
    if folder.is_symlink() or any(
        p.is_symlink() or not p.is_file() for p in folder.iterdir()
    ):
        raise ValueError("Unexpected output type")
    r = json.loads((folder / "report.json").read_text())
    if (
        digest(raw) != e["image_sha256"]
        or r["source_sha256"] != e["image_sha256"]
        or r["method"] != method
    ):
        raise ValueError("Source or method mismatch")
    truth = {}
    for p, t in zip(photos, e["targets"], strict=True):
        ref = (keys / (p["sha256"] + ".jpg")).read_bytes()
        if digest(ref) != p["sha256"]:
            raise ValueError("Changed original")
        h = t["clusters"][0] * BLOCK
        if h in truth:
            raise ValueError("Duplicate target header")
        truth[h] = (ref, t)
    c = Counter(
        images=1,
        targets=len(truth),
        intact=sum(not t["damaged"] for _, t in truth.values()),
        seconds=r["seconds"],
        peak_kib=r["peak_kib"],
        probes=r["probes"],
        volume_bytes=len(raw),
    )
    c["damaged"] = len(truth) - c["intact"]
    used = set()
    names = {"report.json"}
    exported = set()
    exact = set()
    wrong = []
    graph_hash = None
    if method != "baseline":
        names.add("actions.npz")
        with np.load(folder / "actions.npz", allow_pickle=False) as f:
            g = dict(f)
        values = g.pop("values")
        graph_hash = digest(b"".join(g[k].tobytes() for k in sorted(g)))
        y, counts = labels(g, e["targets"])
        scores = ranking(g, y, values)
        if counts["available"] != scores["joins"]:
            raise ValueError("Ranking denominator mismatch")
        c.update({"rank_" + k: v for k, v in scores.items()})
        c["eligible_joins"] = counts["joins"]
        c["initial_hits"] = counts["initial"]
    seen = set()
    for record in r["outputs"]:
        h = record["header"]
        if h in seen:
            raise ValueError("Duplicate decision")
        seen.add(h)
        if record["status"] == "rejected":
            if record.get("extents") or "name" in record:
                raise ValueError("Rejected output has file data")
            continue
        name = record["name"]
        if h in exported or name in names or Path(name).name != name:
            raise ValueError("Duplicate output")
        names.add(name)
        exported.add(h)
        data = (folder / name).read_bytes()
        verify_copy(raw, record, data)
        for offset, n in record["extents"]:
            for block in range(offset // BLOCK, (offset + n - 1) // BLOCK + 1):
                if block in used or allocated(bits, block):
                    raise ValueError("Overlapping or allocated output")
                used.add(block)
        ref, t = truth.get(h, (None, None))
        if record["status"] == "partial":
            c["partial"] += 1
            if not ref or not ref.startswith(data):
                c["impure_partial"] += 1
            else:
                c["verified_prefix_bytes"] += len(data)
        elif record["status"] == "complete":
            if ref == data and not t["damaged"]:
                exact.add(h)
            else:
                wrong.append(h)
                c["wrong_on_damaged"] += int(bool(t and t["damaged"]))
        else:
            raise ValueError("Unknown output")
    if names != {p.name for p in folder.iterdir()}:
        raise ValueError("Unreported output")
    c.update(exact=len(exact), wrong=len(wrong), no_export=len(set(truth) - exported))
    misses = sorted(
        h for h, (_, t) in truth.items() if not t["damaged"] and h not in exact
    )
    return {
        "group": group,
        "case": e["case"],
        "volume": image.stem,
        "graph": graph_hash,
        "counts": dict(c),
        "misses": misses,
        "wrong": wrong,
    }


def ratio(a, b):
    return round(a / b, 6) if b else None


def summary(rows):
    c = Counter()
    for row in rows:
        c.update(row["counts"])
    c["peak_kib"] = max(r["counts"]["peak_kib"] for r in rows)
    c["seconds"] = round(c["seconds"], 4)
    claims = c["exact"] + c["wrong"]
    fields = "images targets intact damaged exact wrong wrong_on_damaged partial impure_partial verified_prefix_bytes no_export probes seconds peak_kib"
    d = {k: c[k] for k in fields.split()}
    d.update(
        exact_rate=ratio(c["exact"], c["intact"]),
        all_rate=ratio(c["exact"], c["targets"]),
        false_complete_rate=ratio(c["wrong"], claims),
        coverage=ratio(claims, c["targets"]),
        seconds_per_gib=ratio(c["seconds"] * 1024**3, c["volume_bytes"]),
        exact_per_minute=ratio(c["exact"] * 60, c["seconds"]),
    )
    if rows[0]["graph"] is not None:
        d.update({k: v for k, v in c.items() if k.startswith("rank_")})
        d.update(
            eligible_joins=c["eligible_joins"],
            initial_hits=c["initial_hits"],
            recall=ratio(c["rank_joins"], c["eligible_joins"]),
        )
        for k in ("top1", "top5"):
            d[k] = ratio(c["rank_" + k], c["rank_joins"])
            d[k + "_overall"] = ratio(c["rank_" + k], c["eligible_joins"])
    return d


def paired(records):
    """Percentile interval for paired differences, resampling whole photo groups."""
    groups = sorted({r["group"] for r in records["gnn"]})
    rng = np.random.default_rng(47)
    choices = rng.integers(len(groups), size=(10000, len(groups)))

    def totals(method, k):
        return np.array(
            [
                sum(r["counts"][k] for r in records[method] if r["group"] == g)
                for g in groups
            ]
        )

    intact = totals("gnn", "intact")
    result = {}
    for m in records:
        if m == "gnn":
            continue
        diff = totals("gnn", "exact") - totals(m, "exact")
        samples = 100 * diff[choices].sum(1) / intact[choices].sum(1)
        result[m] = {
            "groups": len(groups),
            "gain_pp": round(float(100 * diff.sum() / intact.sum()), 4),
            "ci95": np.percentile(samples, [2.5, 97.5]).round(4).tolist(),
        }
    return result


def report(items, out, methods):
    records = {m: [] for m in methods}
    for item in items:
        hashes = set()
        for method in methods:
            row = check(item, out / method / item[1].stem / "files", method)
            if row["graph"]:
                hashes.add(row["graph"])
            records[method].append(row)
        if len(hashes) > 1:
            raise ValueError("Candidate lists differ")
    cases = sorted({r["case"] for r in records[methods[0]]})
    result = {}
    for m, rows in records.items():
        result[m] = {
            "all": summary(rows),
            **{c: summary([r for r in rows if r["case"] == c]) for c in cases},
        }
        print(m, result[m]["all"], flush=True)
    save(out / "summary.json", result)
    save(out / "records.json", records)
    if "gnn" in methods:
        save(out / "paired.json", paired(records))


def verify_freeze(fresh, models):
    lock = json.loads((models.parent / "freeze.json").read_text())
    if digest((fresh / "seal.json").read_bytes()) != lock["holdout_seal_sha256"]:
        raise ValueError("Fresh manifest differs from freeze")
    if (
        any(not p.is_file() for p in models.iterdir())
        or {p.name: digest(p.read_bytes()) for p in models.iterdir()}
        != lock["model_sha256"]
    ):
        raise ValueError("Frozen checkpoints differ")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("pilot", "previous", "fresh", "models", "out"):
        p.add_argument(name, type=Path)
    p.add_argument("--split", required=True, choices=["validation", "fresh"])
    p.add_argument("--jobs", type=int, default=4)
    p.add_argument("--score-only", action="store_true")
    a = p.parse_args()
    if a.split == "fresh":
        verify_freeze(a.fresh, a.models)
    items = list(volumes(a.pilot, a.previous, a.fresh, a.split))
    if not a.score_only:
        a.out.mkdir(parents=True, exist_ok=False)
        tasks = [(item, m, a.models, a.out) for item in items for m in ALL]
        random.Random(47).shuffle(tasks)
        with ThreadPoolExecutor(a.jobs) as workers:
            for i, _ in enumerate(workers.map(one, tasks), 1):
                if i % 20 == 0:
                    print(i, len(tasks), flush=True)
    report(items, a.out, ALL)
