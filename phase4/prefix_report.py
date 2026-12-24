"""Recompute group-level comparisons from saved scores, without fitting."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from itertools import pairwise
from pathlib import Path

import numpy as np

from benchmark.photos import digest
from benchmark.pilot import save

from .data import labels
from .evaluate import summary
from .graph import BLOCK
from .holdout import cohort
from .prefix_eval import REFERENCE, verify
from .prefix_reader import COMPARISON, heuristic
from .prefix_score import predict
from .reader import predict as original
from .scoring import ranking

SEED = 414716


def load(path):
    return json.loads(path.read_text())


def source(row):
    return row["group"].split("-")[0]


def matched(rows):
    return [
        r
        for r in rows
        if source(r) in ("pets", "imagenette")
        and "-extra" not in r["group"]
        and r["case"] not in ("mixed_shuffle", "variable")
    ]


def aggregate(rows):
    groups = defaultdict(Counter)
    for r in rows:
        groups[r["group"]].update(r["counts"])
    return groups


def draw(groups, rng):
    names = sorted(groups)
    ids = defaultdict(list)
    for i, name in enumerate(names):
        ids[name.split("-")[0]].append(i)
    return np.column_stack([rng.choice(v, size=(10000, len(v))) for v in ids.values()])


def rates(groups, idx, num, den):
    a, b = np.array([[groups[g][num], groups[g][den]] for g in sorted(groups)]).T
    return a.sum() / b.sum(), a[idx].sum(1) / b[idx].sum(1)


def interval(left, right):
    est = 100 * (left[0] - right[0])
    bounds = np.percentile(100 * (left[1] - right[1]), [2.5, 97.5])
    return {"delta_pp": round(float(est), 4), "ci95": bounds.round(4).tolist()}


def compare(records):
    base = aggregate(records["prefix"])
    idx = draw(base, np.random.default_rng(SEED))
    output = {}
    pairs = [
        ("top1", "rank_top1", "rank_joins"),
        ("top5", "rank_top5", "rank_joins"),
        ("files", "exact", "intact"),
    ]
    for method, rows in records.items():
        if method == "prefix":
            continue
        other = aggregate(rows)
        if set(other) != set(base) or any(
            other[k][d] != base[k][d] for k in base for _, _, d in pairs
        ):
            raise ValueError("Mismatched denominators")
        output[method] = {}
        for key, n, d in pairs:
            output[method][key] = interval(
                rates(base, idx, n, d), rates(other, idx, n, d)
            )
            diff = np.array([base[k][n] - other[k][n] for k in sorted(base)])
            output[method][key]["wins_ties_losses"] = [
                int((diff > 0).sum()),
                int((diff == 0).sum()),
                int((diff < 0).sum()),
            ]
    return output


def gap(training, validation, test):
    results = {}
    for m in COMPARISON:
        sets = [aggregate(matched(r[m])) for r in (training, validation, test)]
        rng = np.random.default_rng(SEED)
        output = {}
        for key, n, d in [
            ("top1", "rank_top1", "rank_joins"),
            ("top5", "rank_top5", "rank_joins"),
        ]:
            stats = [rates(g, draw(g, rng), n, d) for g in sets]
            delta = interval(stats[0], stats[2])
            for name, groups in zip(
                ("train", "validation", "fresh"), sets, strict=True
            ):
                totals = sum(groups.values(), Counter())
                delta[name] = [totals[n], totals[d]]
            output[key] = delta
        results[m] = output
    return results


def development(root, out):
    records = {m: [] for m in COMPARISON}
    lock = load(out / "lock.json")
    path = root / "train"
    if digest((path / "index.json").read_bytes()) != lock["indexes"]["train"]:
        raise ValueError("Changed training index")
    for r in load(path / "index.json"):
        folder = path / r["name"]
        if any(
            digest((folder / (k + ext)).read_bytes()) != r[k]
            for k, ext in (("graph", ".npz"), ("labels", ".npy"))
        ):
            raise ValueError("Changed development graph")
        with np.load(folder / "graph.npz", allow_pickle=False) as f:
            g = dict(f)
        y = np.load(folder / "labels.npy", allow_pickle=False)
        for m in COMPARISON:
            if m == "gnn":
                scores = original(g, m, REFERENCE)
            elif m == "rule":
                scores = heuristic(g)
            else:
                scores = predict(g, m, out / "models")
            c = ranking(g, y, scores)
            records[m].append(
                {
                    "case": r["case"],
                    "group": r["group"],
                    "counts": {"rank_" + k: v for k, v in c.items()},
                }
            )
    return records


def route_diagnostic(g, targets):
    """Exploratory diagnostic only. Count each intact fragmented target once.

    Check the unmasked top choice for every required join. Do not rerun
    search or emit any files. A retrieval failure counts as a failed route.
    """
    spans = {tuple(pair): i for i, pair in enumerate(g["spans"])}
    s, t = g["edges"]
    best = {}
    for i in np.unique(s):
        idx = np.flatnonzero(s == i)
        best[i] = t[idx[g["values"][idx].argmax()]]
    counts = Counter()
    for item in targets:
        if item["damaged"]:
            continue
        row = item["clusters"]
        cuts = (
            [0]
            + [i for i in range(1, len(row)) if row[i] != row[i - 1] + 1]
            + [len(row)]
        )
        if len(cuts) == 2:
            continue
        nodes = [
            spans.get((row[i] * BLOCK, (j - i) * BLOCK)) for i, j in pairwise(cuts)
        ]
        counts["fragmented"] += 1
        if None in nodes:
            counts["missing_node"] += 1
        elif all(best.get(i) == j for i, j in pairwise(nodes)):
            counts["every_link_first"] += 1
    return counts


def breakdown(root, test, out):
    buckets = {m: defaultdict(Counter) for m in COMPARISON}
    for item in cohort(root, out / "seal.json"):
        _, img, _, _, e = item
        for m in COMPARISON:
            with np.load(
                test / img.stem / m / "volume/files/actions.npz", allow_pickle=False
            ) as f:
                g = dict(f)
            buckets[m]["intact_routes"].update(route_diagnostic(g, e["targets"]))
            y, _ = labels(g, e["targets"])
            s, t = g["edges"]
            for k in np.flatnonzero(y == 1):
                label = (
                    "header"
                    if g["x"][s[k], 0]
                    else "end_marker_target"
                    if g["x"][t[k], 1]
                    else "interior"
                )
                idx = np.flatnonzero(s == s[k])
                best = idx[g["values"][idx].argmax()]
                buckets[m][label].update(
                    total=1, first=int(best == k), premature=int(s[best] == t[best])
                )
    return buckets


def tables(records, filename):
    with filename.open("w", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["slice", "method", *summary(records["prefix"]).keys()],
            lineterminator="\n",
        )
        writer.writeheader()
        for m, rows in records.items():
            for label in [
                "all",
                "matched",
                *sorted({source(r) for r in rows}),
                *sorted({r["case"] for r in rows}),
            ]:
                if label == "all":
                    subset = rows
                elif label == "matched":
                    subset = matched(rows)
                else:
                    subset = [r for r in rows if label in (source(r), r["case"])]
                if subset:
                    writer.writerow({"slice": label, "method": m, **summary(subset)})


def run(graphs, validation, holdout, test, transfer, out):
    verify(out / "models")
    dev = development(graphs, out)
    runs = {
        k: load(d / "records.json")
        for k, d in (("dev", validation), ("fresh", test), ("transfer", transfer))
    }
    for name, records in runs.items():
        tables(records, out / (name + ".csv"))
    save(out / "intervals.json", compare(runs["fresh"]))
    save(out / "matched.json", gap(dev, runs["dev"], runs["fresh"]))
    save(out / "by_position.json", breakdown(holdout, test, out))
    save(
        out / "training_counts.json",
        {m: dict(sum(aggregate(rows).values(), Counter())) for m, rows in dev.items()},
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("graphs", "validation", "holdout", "test", "transfer", "out"):
        p.add_argument(name, type=Path)
    run(**vars(p.parse_args()))
