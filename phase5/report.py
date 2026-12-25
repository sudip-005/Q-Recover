"""Summarize paired runs without treating repeated layouts or seeds as photos."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from phase4.evaluate import summary

from .fixtures import CASES
from .reader import REGIMES, label, runs
from .search import METHODS


def write(path, rows):
    with path.open("w", newline="") as f:
        table = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        table.writeheader()
        table.writerows(rows)


def load(path, expected):
    index = json.loads((path / "index.json").read_text())
    if len(index) != expected or len({v for _, _, v in index}) != expected:
        raise ValueError("Missing or repeated volumes")
    records = defaultdict(list)
    for group, case, volume in index:
        comparisons = json.loads((path / (volume + ".json")).read_text())
        if set(comparisons) != {label(c) for c in runs()}:
            raise ValueError("Missing comparison arm")
        if len({(r["graph"], r["scores"]) for r in comparisons.values()}) != 1:
            raise ValueError("Unpaired scores")
        for c in runs():
            r = comparisons[label(c)]
            if (r["group"], r["case"], r["volume"]) != (group, case, volume):
                raise ValueError("Unpaired result")
            records[c].append(r)
    return records


def breakdown(rows):
    counts = Counter()
    for r in rows:
        logs = {x["header"]: x for x in r["log"]}
        reasons = {x["header"]: x.get("reason") for x in r["outputs"]}
        for h in r["misses"]:
            record = logs.get(h, {})
            if reasons.get(h):
                counts[reasons[h]] += 1
            elif h not in reasons:
                counts["no_header"] += 1
            elif record.get("ambiguous"):
                counts["ambiguous"] += 1
            elif record.get("cut"):
                counts["budget_hit"] += 1
            else:
                counts["no_accepted_path"] += 1
    return counts


def aggregate(rows):
    stats = summary(rows)
    result = {
        k: stats[k]
        for k in (
            "images",
            "intact",
            "damaged",
            "exact",
            "wrong",
            "wrong_on_damaged",
            "partial",
            "impure_partial",
            "no_export",
            "exact_rate",
            "all_rate",
            "false_complete_rate",
            "coverage",
            "verified_prefix_bytes",
            "peak_kib",
            "probes",
            "seconds",
            "seconds_per_gib",
            "exact_per_minute",
            "rank_top1",
            "rank_joins",
            "eligible_joins",
        )
    }
    totals = Counter()
    for r in rows:
        totals.update(r["counts"])
    for k in (
        "evaluations",
        "trials",
        "cut",
        "headers",
        "withheld",
        "search_seconds",
        "search_export_seconds",
        "overrun_seconds",
    ):
        result[k] = round(totals[k], 6)
    misses = breakdown(rows)
    if sum(misses.values()) != stats["intact"] - stats["exact"]:
        raise ValueError("Inconsistent misses")
    for k in (
        "no_header",
        "ambiguous",
        "budget_hit",
        "invalid_xmp",
        "competing_header",
        "no_accepted_path",
    ):
        result["miss_" + k] = misses[k]
    if any("policy" in r for r in rows):
        if {r.get("policy") for r in rows} != {"beam-512-v1"}:
            raise ValueError("Mixed export policies")
        result["policy"] = "beam-512-v1"
        result["confirmation_seconds"] = round(totals["confirmation_seconds"], 6)
        for reason in ("unconfirmed_path", "incomplete_search"):
            result["miss_" + reason] = misses[reason]
    return result


def summary_table(records):
    return [
        {"regime": regime, "method": m, "seed": seed, **aggregate(rows)}
        for (regime, m, seed), rows in records.items()
    ]


def select(records, regime, method):
    return [rows for (r, m, _), rows in records.items() if r == regime and m == method]


def grouped(samples, numerator, denominator):
    total = defaultdict(lambda: np.zeros(2))
    for rows in samples:
        for row in rows:
            c = row["counts"]
            total[row["group"]] += np.array(
                [c.get(numerator, 0), c.get(denominator, 0)]
            ) / len(samples)
    return total


def interval(a, b, numerator="exact", denominator="intact"):
    left = grouped(a, numerator, denominator)
    right = grouped(b, numerator, denominator)
    if not left or left.keys() != right.keys():
        raise ValueError("Unpaired groups")
    rng = np.random.default_rng(51007)
    resampled = np.zeros((10000, 4))
    totals = np.zeros(4)
    for src in sorted({g.split("-")[0] for g in left}):
        keys = sorted(g for g in left if g.split("-")[0] == src)
        x = np.array([np.r_[left[k], right[k]] for k in keys])
        totals += x.sum(axis=0)
        resampled += x[rng.integers(len(keys), size=(10000, len(keys)))].sum(axis=1)

    def rates(a):
        if np.any(a[..., 1::2] <= 0):
            raise ValueError("No eligible observations")
        return 100 * a[..., ::2] / a[..., 1::2]

    ra, rb = rates(totals)
    delta = rates(resampled)
    lo, hi = np.percentile(delta[:, 0] - delta[:, 1], [2.5, 97.5])
    return {
        k: round(float(v), 5)
        for k, v in zip(
            ("first_pct", "second_pct", "difference_pp", "lower_pp", "upper_pp"),
            (ra, rb, ra - rb, lo, hi),
            strict=True,
        )
    }


def table(records, known):
    paired = []
    by_case = []
    for regime in REGIMES:
        beam = select(records, regime, "beam")
        for method in (*METHODS, "phase42"):
            samples = select(
                records, regime if method != "phase42" else "reference", method
            )
            if method != "beam":
                paired.append(
                    {
                        "regime": regime,
                        "first": method,
                        "second": "beam",
                        **interval(samples, beam),
                    }
                )
            if method == "phase42" and regime == "time":
                continue
            for case in (*CASES, "all"):
                groups = [
                    [r for r in rows if case in ("all", r["case"])] for rows in samples
                ]
                stats = [aggregate(rows) for rows in groups]
                by_case.append(
                    {
                        "regime": regime if method != "phase42" else "reference",
                        "method": method,
                        "layout": case,
                        "runs": len(stats),
                        **{
                            k: round(sum(s[k] for s in stats) / len(stats), 5)
                            for k in (
                                "intact",
                                "damaged",
                                "exact",
                                "wrong",
                                "wrong_on_damaged",
                                "partial",
                                "impure_partial",
                                "no_export",
                                "seconds",
                                "search_export_seconds",
                                "evaluations",
                            )
                        },
                    }
                )
    fresh = select(records, "calls", "beam")[0]
    if {r["graph"] for r in known} & {r["graph"] for r in fresh}:
        raise ValueError("Repeated graph")
    if Counter((r["group"], r["case"]) for r in fresh) != Counter(
        (r["group"], r["case"]) for r in known
    ):
        raise ValueError("Different workload schedules")
    comparisons = []
    for src in ("all", "pets", "imagenette"):

        def subset(rows, source=src):
            return [
                r
                for r in rows
                if source == "all" or r["group"].startswith(source + "-")
            ]

        a, b = subset(known), subset(fresh)
        for metric, denom in (("exact", "intact"), ("rank_top1", "rank_joins")):
            x = grouped([a], metric, denom)
            y = grouped([b], metric, denom)
            comparisons.append(
                {
                    "source": src,
                    "metric": metric,
                    "known_n": int(sum(x.values())[1]),
                    "fresh_n": int(sum(y.values())[1]),
                    "known_hits": int(sum(x.values())[0]),
                    "fresh_hits": int(sum(y.values())[0]),
                    "known_wrong": sum(r["counts"]["wrong"] for r in a),
                    "fresh_wrong": sum(r["counts"]["wrong"] for r in b),
                    **interval([a], [b], metric, denom),
                }
            )
    return paired, by_case, comparisons


def group_counts(records, known):
    """Public sufficient statistics for the paired intervals, with no answer maps."""
    rows = []
    for config, batch in [*records.items(), (("known", "beam", 42), known)]:
        groups = defaultdict(Counter)
        for r in batch:
            groups[r["group"]].update(r["counts"])
        for name, c in sorted(groups.items()):
            rows.append(
                {
                    "group": name,
                    "regime": config[0],
                    "method": config[1],
                    "seed": config[2],
                    **{
                        k: c[k]
                        for k in (
                            "intact",
                            "exact",
                            "damaged",
                            "wrong",
                            "rank_top1",
                            "rank_joins",
                        )
                    },
                }
            )
    return rows


def report(validation, fresh, known, out):
    dev = load(validation, 37)
    records = load(fresh, 144)
    policies = {
        r.get("policy") for d in (dev, records) for rows in d.values() for r in rows
    }
    if len(policies) != 1:
        raise ValueError("Mixed export policies")
    seen = [r for f in sorted(known.glob("*.json")) for r in json.loads(f.read_text())]
    paired, by_case, comparisons = table(records, seen)
    out.mkdir(exist_ok=True, parents=True)
    for name, rows in (
        ("validation", summary_table(dev)),
        ("fresh", summary_table(records)),
        ("by_layout", by_case),
        ("paired", paired),
        ("memorization", comparisons),
        ("groups", group_counts(records, seen)),
    ):
        write(out / f"{name}.csv", rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("validation", "fresh", "known", "out"):
        parser.add_argument(key, type=Path)
    report(**vars(parser.parse_args()))
