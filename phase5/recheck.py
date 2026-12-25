"""Verify the published paired intervals from anonymous group counts only."""

import argparse
import csv
from collections import Counter, defaultdict
from pathlib import Path

from .fixtures import PER_SOURCE, SPLITS
from .reader import REGIMES, runs
from .report import interval, select
from .search import METHODS


def check(root):
    records = defaultdict(list)
    with (root / "groups.csv").open() as f:
        for row in csv.DictReader(f):
            key = row.pop("regime"), row.pop("method"), int(row.pop("seed"))
            name = row.pop("group")
            records[key].append(
                {"group": name, "counts": {k: int(v) for k, v in row.items()}}
            )
    expected = {f"{s}-{k}" for s in SPLITS for k in range(0, PER_SOURCE, 10)}
    if set(records) != {*runs(), ("known", "beam", 42)}:
        raise ValueError("Incomplete arm set")
    aligned = {}
    for config, rows in records.items():
        if len(rows) != len(expected) or {r["group"] for r in rows} != expected:
            raise ValueError("Incomplete photo groups")
        for r in rows:
            c = r["counts"]
            if config[0] != "known":
                basis = tuple(
                    c[k] for k in ("intact", "damaged", "rank_top1", "rank_joins")
                )
                if aligned.setdefault(r["group"], basis) != basis:
                    raise ValueError("Unpaired group counts")
            if (
                any(v < 0 for v in c.values())
                or c["intact"] + c["damaged"] != 60
                or c["exact"] > c["intact"]
                or c["rank_top1"] > c["rank_joins"]
                or c["wrong"] + c["exact"] > 60
            ):
                raise ValueError("Impossible group counts")

    def verify_csv(name, rows):
        with (root / name).open() as f:
            table = list(csv.DictReader(f))
        if len(rows) != len(table):
            raise ValueError(f"Incomplete table in {name}")
        for expected_row, stored in zip(rows, table, strict=True):
            if any(str(v) != stored[k] for k, v in expected_row.items()):
                raise ValueError(f"Inconsistent result in {name}")

    fresh = []
    for regime, method, seed in runs():
        totals = Counter()
        for row in records[regime, method, seed]:
            totals.update(row["counts"])
        fresh.append({"regime": regime, "method": method, "seed": seed, **totals})
    verify_csv("fresh.csv", fresh)
    paired = []
    for regime in REGIMES:
        for method in (*METHODS, "phase42"):
            if method == "beam":
                continue
            a = select(records, "reference" if method == "phase42" else regime, method)
            b = select(records, regime, "beam")
            paired.append(
                {"regime": regime, "first": method, "second": "beam", **interval(a, b)}
            )
    verify_csv("paired.csv", paired)
    checks = []
    for src in ("all", *SPLITS):
        arms = [
            [
                r
                for r in records[(regime, "beam", 42)]
                if src == "all" or r["group"].startswith(src + "-")
            ]
            for regime in ("known", "calls")
        ]
        for metric, denom in (("exact", "intact"), ("rank_top1", "rank_joins")):
            checks.append(
                {
                    "source": src,
                    "metric": metric,
                    **{
                        f"{prefix}_{key}": sum(r["counts"][field] for r in arm)
                        for prefix, arm in zip(("known", "fresh"), arms, strict=True)
                        for key, field in (
                            ("n", denom),
                            ("hits", metric),
                            ("wrong", "wrong"),
                        )
                    },
                    **interval([arms[0]], [arms[1]], metric, denom),
                }
            )
    verify_csv("memorization.csv", checks)
    return len(paired) + len(checks)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", type=Path, default=Path("results/phase5"))
    print(f"Verified {check(parser.parse_args().root)} paired intervals.")
