"""Offline tables for previously scored images. Does not rerun inference."""

import argparse
import csv
import itertools
from collections import Counter
from pathlib import Path

import numpy as np

from benchmark.pilot import save

from .data import volumes
from .evaluate import ALL, paired, summary
from .freeze import load
from .graph import BLOCK
from .reader import STOP, WIDTH, jpeg, predict
from .scoring import ranking


def source(r):
    return r["group"].split("-")[0]


def summaries(records, dest):
    def rows():
        yield "all", records
        for field in (source, lambda r: r["case"]):
            for key in sorted({field(r) for r in records["gnn"]}):
                yield (
                    key,
                    {
                        m: [r for r in data if field(r) == key]
                        for m, data in records.items()
                    },
                )

    with dest.open("w", newline="") as f:
        cols = [
            "slice",
            "method",
            *summary(records["gnn"]).keys(),
            "gnn_gain_pp",
            "low95",
            "high95",
        ]
        writer = csv.DictWriter(f, cols, lineterminator="\n", extrasaction="raise")
        writer.writeheader()
        for key, slice_ in rows():
            valid = all(
                any(r["counts"]["intact"] for r in slice_["gnn"] if r["group"] == g)
                for g in {r["group"] for r in slice_["gnn"]}
            )
            pairs = paired(slice_) if valid else {}
            for m, data in slice_.items():
                entry = {"slice": key, "method": m, **summary(data)}
                if m in pairs:
                    lo, hi = pairs[m]["ci95"]
                    entry.update(gnn_gain_pp=pairs[m]["gain_pp"], low95=lo, high95=hi)
                writer.writerow(entry)


def diagnose(folder, target, original):
    """Observable flags on the true path. Rank alone cannot prove beam pruning."""
    with np.load(folder / "actions.npz", allow_pickle=False) as f:
        spans = {tuple(r): i for i, r in enumerate(f["spans"])}
        s, t = f["edges"]
        v = f["values"]
    row = target["clusters"]
    cuts = (
        [0] + [i for i in range(1, len(row)) if row[i] != row[i - 1] + 1] + [len(row)]
    )
    path = [
        spans.get((row[i] * BLOCK, (j - i) * BLOCK))
        for i, j in itertools.pairwise(cuts)
    ]
    if None in path:
        return "retrieval"
    worst = 0
    for a, b in itertools.pairwise(path):
        idx = np.flatnonzero(s == a)
        order = idx[np.argsort(-v[idx], kind="stable")]
        if b not in t[order]:
            return "retrieval"
        p_stop = v[idx[t[idx] == a]][0] - np.logaddexp.reduce(v[idx])
        if p_stop >= np.log(STOP):
            return "stop"
        worst = max(worst, 1 + int(np.flatnonzero(t[order] == b)[0]))
    _, second, third, interior = jpeg.edge_costs(original)
    if (
        second > jpeg.MAX_SECOND_EDGE
        or third > jpeg.MAX_THIRD_EDGE
        or interior > jpeg.MAX_INTERIOR_EDGE
    ):
        return "edge_limit"
    return "rank_below_beam" if worst > WIDTH else "other_search_or_acceptance"


def comparison(graphs, models, validation, fresh):
    # Match the eight workloads represented in all three partitions.
    by = {}
    for name, records in (("validation", validation), ("fresh", fresh)):
        for src in ("pets", "imagenette"):
            rows = [
                r
                for r in records["gnn"]
                if source(r) == src and r["case"] != "mixed_shuffle"
            ]
            c = summary(rows)
            by[f"{name}/{src}"] = {
                k: c["rank_" + k]
                for k in ("joins", "top1", "top5", "missing", "continued")
            }
    for item in load(graphs / "train/index.json"):
        if source(item) == "flowers" or "-extra" in item["group"]:
            continue
        folder = graphs / "train" / item["name"]
        with np.load(folder / "graph.npz", allow_pickle=False) as f:
            g = dict(f)
        y = np.load(folder / "labels.npy", allow_pickle=False)
        by.setdefault("train/" + source(item), Counter()).update(
            ranking(g, y, predict(g, "gnn", models))
        )
    return by


def run(pilot, previous, fresh, graphs, initial, expanded, evaluation, out):
    selected = load(out / "selection.json")["selected"]
    trials = {
        t: load(p / "records.json")
        for t, p in [("initial", initial), ("expanded", expanded)]
    }
    val = {m: trials[selected.get(m, "initial")][m] for m in ALL}
    test = load(evaluation / "records.json")
    summaries(val, out / "validation.csv")
    summaries(test, out / "fresh.csv")
    save(out / "matched.json", comparison(graphs, out / "models", val, test))
    save(out / "paired.json", paired(test))
    items = list(volumes(pilot, previous, fresh, "fresh"))
    fingerprints = {}
    problems = {}
    for m, rows in test.items():
        counts = Counter()
        for r, (_, image, keys, photos, e) in zip(rows, items, strict=True):
            if image.stem != r["volume"]:
                raise ValueError("Unpaired image")
            if m == "gnn":
                fingerprints[image.stem] = r["graph"]
            for h in r["misses"]:
                target, p = next(
                    (t, p)
                    for t, p in zip(e["targets"], photos, strict=True)
                    if t["clusters"][0] * BLOCK == h
                )
                reason = (
                    "adaptive"
                    if m == "baseline"
                    else diagnose(
                        evaluation / m / image.stem / "files",
                        target,
                        (keys / (p["sha256"] + ".jpg")).read_bytes(),
                    )
                )
                counts[r["case"] + "/" + reason] += 1
        problems[m] = counts
    save(out / "failures.json", problems)
    save(out / "candidates.json", fingerprints)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in (
        "pilot",
        "previous",
        "fresh",
        "graphs",
        "initial",
        "expanded",
        "evaluation",
        "out",
    ):
        p.add_argument(name, type=Path)
    run(**vars(p.parse_args()))
