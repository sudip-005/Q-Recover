"""Fit on disjoint groups, select a threshold on validation and write a locked model."""

import argparse
import json
import math
import re
from pathlib import Path

import numpy as np

from benchmark.photos import digest
from benchmark.pilot import save

from .fixtures import CASES, PER_SOURCE, SPLITS
from .model import choose_cut, estimate, matrix, train

ROOT = Path(__file__).resolve().parents[1] / "results/phase6"


def read(folder, arm, seal):
    index = json.loads((folder / "index.json").read_text())
    if index["arm"] != arm or index["seal"] != digest(seal.read_bytes()):
        raise ValueError("Wrong cohort")
    expected = {
        (f"{arm}-{s}-{i}", case)
        for s in SPLITS
        for i in range(0, PER_SOURCE[arm], 10)
        for case in CASES
    }
    rows = []
    for name, h in index["records"].items():
        if not re.fullmatch("[0-9a-f]{20}", name):
            raise ValueError("Invalid record name")
        blob = (folder / (name + ".json")).read_bytes()
        if digest(blob) != h:
            raise ValueError("Changed observation")
        row = json.loads(blob)
        key = row["group"], row["case"]
        if key not in expected:
            raise ValueError("Unexpected group or repeated case")
        expected.remove(key)
        c = row["counts"]
        for field in ("image", "graph"):
            if not re.fullmatch("[0-9a-f]{64}", row[field]):
                raise ValueError("Invalid observation fingerprint")
        if any(
            type(c.get(k, 0)) is not int or c.get(k, 0) < 0
            for k in (
                "targets",
                "intact",
                "damaged",
                "exact",
                "wrong",
                "partial",
                "no_export",
                "impure_partial",
                "wrong_on_damaged",
            )
        ) or (
            c["intact"] + c["damaged"] != c["targets"]
            or c["exact"] > c["intact"]
            or c.get("wrong_on_damaged", 0) > min(c["wrong"], c["damaged"])
            or c.get("impure_partial", 0) > c.get("partial", 0)
            or c["no_export"] > c["targets"]
        ):
            raise ValueError("Inconsistent observation counts")
        ys = [example["exact"] for example in row["candidates"]]
        if (
            not all(type(y) is bool for y in ys)
            or sum(ys) != c["exact"]
            or len(ys) - sum(ys) != c["wrong"]
            or c["targets"] != 10
        ):
            raise ValueError("Invalid labels")
        rows.append(row)
    if expected:
        raise ValueError("Incomplete cohort")
    return rows


def distinct(rows):
    for field in ("image", "graph"):
        if len({r[field] for r in rows}) != len(rows):
            raise ValueError("Repeated " + field)


def data(rows):
    examples = [(r["group"], e) for r in rows for e in r["candidates"]]
    return (
        matrix([e["features"] for _, e in examples]),
        np.array([e["exact"] for _, e in examples], dtype=float),
        np.array([group for group, _ in examples]),
    )


def select_model(x, y, groups):
    fold = np.asarray([int(g.split("-")[-1]) // 10 % 6 for g in groups])
    if set(fold) != set(range(6)):
        raise ValueError("Empty validation fold")
    table = []
    for penalty in (None, 50, 10):
        losses = []
        for k in range(6):
            use = fold == k
            model = train(x[~use], y[~use], penalty)
            loss = (estimate(model, x[use]) - y[use]) ** 2
            for g in sorted(set(groups[use])):
                losses.append(float(loss[groups[use] == g].mean()))
        table.append(
            {
                "penalty": penalty,
                "brier": float(np.mean(losses)),
                "se": float(np.std(losses, ddof=1) / math.sqrt(len(losses))),
            }
        )
    best = min(table, key=lambda a: a["brier"])
    chosen = next(a for a in table if a["brier"] <= best["brier"] + best["se"])
    return train(x, y, chosen["penalty"]), table


def fit(training, validation, out, seal):
    first = read(training, "fit", seal)
    second = read(validation, "validation", seal)
    distinct(first + second)
    x, y, groups = data(first)
    model, cv = select_model(x, y, groups)
    model["prior"] = float((y.sum() + 0.5) / (len(y) + 1))
    a, b, g = data(second)
    cutoff, trials = choose_cut(estimate(model, a), b, g)
    model["threshold"] = cutoff
    model["seal"] = digest(seal.read_bytes())
    model["indexes"] = {
        k: digest((d / "index.json").read_bytes())
        for k, d in (("fit", training), ("validation", validation))
    }
    out.mkdir(parents=True, exist_ok=False)
    save(out / "model.json", model)
    save(
        out / "selection.json",
        {
            "fit_count": len(y),
            "fit_errors": int(sum(y == 0)),
            "validation_count": len(b),
            "validation_errors": int(sum(b == 0)),
            "group_cv": cv,
            "thresholds": trials,
        },
    )
    print("model", digest((out / "model.json").read_bytes()), "threshold", cutoff)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("training", "validation", "out"):
        p.add_argument(key, type=Path)
    p.add_argument("--seal", type=Path, default=ROOT / "seal.json")
    fit(**vars(p.parse_args()))
