"""Report frozen policy performance without refitting or changing the threshold."""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

import numpy as np

from benchmark.photos import digest
from benchmark.pilot import save
from phase4.evaluate import ratio

from .fixtures import CASES, SPLITS
from .model import accepted, estimate
from .runtime import MODEL_SHA, load_model
from .train import ROOT, data, distinct, read


def metrics(rows, model):
    counts = Counter()
    for r in rows:
        counts.update(r["counts"])
    fields = "images targets intact damaged exact wrong wrong_on_damaged partial impure_partial no_export"
    d = {k: counts[k] for k in fields.split()}
    x, y, _ = data(rows)
    p = estimate(model, x)
    use = np.array([accepted(v, model["threshold"]) for v in p], dtype=bool)
    n = int(use.sum())
    bad = int(sum(y[use] == 0))
    d.update(
        candidates=len(y),
        review=len(y) - n,
        accepted=n,
        errors=bad,
        coverage=ratio(n, counts["targets"]),
        error_rate=ratio(bad, n),
        exact_per_intact=ratio(counts["exact"], counts["intact"]),
        exact_per_candidate=ratio(counts["exact"], len(y)),
        brier=float(np.mean((p - y) ** 2)) if len(y) else None,
        baseline_brier=float(np.mean((model["prior"] - y) ** 2)) if len(y) else None,
    )
    return d


def reliability(rows, model):
    x, y, _ = data(rows)
    p = estimate(model, x)
    bins = []
    membership = np.minimum((p * 10).astype(int), 9)
    for i in range(10):
        use = membership == i
        if use.any():
            bins.append(
                {
                    "lower": i / 10,
                    "upper": (i + 1) / 10,
                    "n": int(use.sum()),
                    "mean_estimate": float(p[use].mean()),
                    "observed": float(y[use].mean()),
                }
            )
    return bins


def intervals(rows):
    """Resample entire groups of ten photos and all their layouts within source."""
    rng = np.random.default_rng(6006)
    totals = np.zeros((10000, 3))
    for src in SPLITS:
        groups = sorted({r["group"] for r in rows if r["group"].split("-")[1] == src})
        values = []
        for g in groups:
            counts = Counter()
            for r in rows:
                if r["group"] == g:
                    counts.update(r["counts"])
            values.append(
                [counts["exact"], counts["intact"], counts["exact"] + counts["wrong"]]
            )
        picks = rng.integers(len(groups), size=(len(totals), len(groups)))
        totals += np.array(values)[picks].sum(axis=1)
    return {
        name: np.quantile(totals[:, 0] / totals[:, k], [0.025, 0.975]).tolist()
        for k, name in enumerate(("exact_per_intact", "exact_per_candidate"), 1)
    }


def write_csv(path, rows):
    with path.open("x", newline="") as stream:
        w = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def report(
    training,
    validation,
    test,
    out,
    *,
    seal=ROOT / "seal.json",
    study=None,
    model_sha=MODEL_SHA,
):
    model = study or load_model()
    indexes = {
        k: digest((d / "index.json").read_bytes())
        for k, d in (("fit", training), ("validation", validation), ("test", test))
    }
    if study is None:
        registered = json.loads((ROOT / "trial/summary.json").read_bytes())["indexes"]
        if indexes["test"] != registered["test"]:
            raise ValueError("Different test observations. Use a separate replication.")
    if model["seal"] != digest(seal.read_bytes()) or any(
        indexes[k] != model["indexes"][k] for k in ("fit", "validation")
    ):
        raise ValueError("Different training or validation data")
    arms = {
        k: read(d, k, seal)
        for k, d in zip(indexes, (training, validation, test), strict=True)
    }
    distinct([row for arm in arms.values() for row in arm])
    table = []
    info = {
        "model_sha256": model_sha,
        "indexes": indexes,
        "threshold": model["threshold"],
        "reliability": {},
    }
    for key, rows in arms.items():
        info["reliability"][key] = reliability(rows, model)
        for case in ("all", *CASES, *SPLITS):
            use = [
                r for r in rows if case in ("all", r["case"], r["group"].split("-")[1])
            ]
            table.append(dict(arm=key, subset=case, **metrics(use, model)))
    info["test_group_bootstrap_95"] = intervals(arms["test"])
    out.mkdir(parents=True, exist_ok=False)
    write_csv(out / "metrics.csv", table)
    write_csv(
        out / "test_groups.csv",
        [
            dict(
                group=g, **metrics([r for r in arms["test"] if r["group"] == g], model)
            )
            for g in sorted({r["group"] for r in arms["test"]})
        ],
    )
    save(out / "summary.json", info)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("training", "validation", "test", "out"):
        p.add_argument(k, type=Path)
    report(**vars(p.parse_args()))
