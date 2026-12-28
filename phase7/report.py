"""Produce aggregate tables from private, post-run observations only."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from benchmark.pilot import save
from phase5.reader import label, runs

from .audit import audit
from .fixtures import SEED


def load(path):
    return json.loads(path.read_bytes())


def write(path, rows):
    with path.open("x", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=list(dict.fromkeys(k for r in rows for k in r)),
            lineterminator="\n",
            restval=0,
        )
        writer.writeheader()
        writer.writerows(rows)


def interval(pairs):
    """Each group contributes a numerator difference and an intact denominator."""
    by_source = defaultdict(list)
    for group in sorted(pairs):
        by_source[group.split("-")[0]].append(pairs[group])
    rng = np.random.default_rng(SEED)
    draws = np.zeros((10000, 2))
    for rows in by_source.values():
        ix = rng.integers(len(rows), size=(len(draws), len(rows)))
        draws += np.asarray(rows)[ix].sum(axis=1)
    total = np.asarray(list(pairs.values())).sum(axis=0)
    if not len(pairs) or (draws[:, 1] <= 0).any():
        raise ValueError("Undefined bootstrap denominator")
    ci = np.quantile(100 * draws[:, 0] / draws[:, 1], [0.025, 0.975])
    return {
        "points": round(float(100 * total[0] / total[1]), 4),
        "low": round(float(ci[0]), 4),
        "high": round(float(ci[1]), 4),
    }


def solvers(root):
    index = load(root / "index.json")
    if (
        len(index) != 16
        or len({r[0] for r in index}) != 16
        or len({r[2] for r in index}) != 16
        or any(r[1] != "variable" for r in index)
    ):
        raise ValueError("Incomplete solver batch")
    configs = list(runs())
    samples = defaultdict(dict)
    for group, _, volume in index:
        data = load(root / (volume + ".json"))
        if (
            set(data) != {label(c) for c in configs}
            or len({(r["graph"], r["scores"]) for r in data.values()}) != 1
        ):
            raise ValueError("Unpaired solver runs")
        for config in configs:
            row = data[label(config)]
            if (
                row["volume"] != volume
                or row["group"] != group
                or row["counts"]["intact"] != 10
            ):
                raise ValueError("Changed trial group")
            samples[config][group] = row["counts"]
    records = []
    contrasts = []
    for (regime, method, seed), sample in samples.items():
        rows = list(sample.values())
        c = Counter()
        for r in rows:
            c.update(r)
        records.append(
            {
                "regime": regime,
                "method": method,
                "seed": seed,
                "intact": c["intact"],
                "exact": c["exact"],
                "wrong": c["wrong"],
                "partial": c["partial"],
                "bad_prefix": c["impure_partial"],
                "calls": c["evaluations"],
                "cut": c["cut"],
                "search_seconds": round(c["search_seconds"], 4),
                "confirmation_seconds": round(c["confirmation_seconds"], 4),
                "seconds_including_shared": round(c["seconds"], 4),
                "peak_batch_kib": max(v["peak_kib"] for v in rows),
            }
        )
    for regime in ("calls", "time"):
        beam = samples[(regime, "beam", 42)]
        for method in ("greedy", "anneal", "genetic", "qiea"):
            sets = [v for k, v in samples.items() if k[:2] == (regime, method)]
            contrasts.append(
                {
                    "regime": regime,
                    "other": method,
                    **interval(
                        {
                            g: (
                                v["exact"] - np.mean([s[g]["exact"] for s in sets]),
                                v["intact"],
                            )
                            for g, v in beam.items()
                        }
                    ),
                }
            )
    return records, contrasts


def aggregate(rows):
    counts = Counter()
    for row in rows:
        counts.update(row["counts"])
    seconds = sum(r["seconds"] for r in rows)
    peaks = [r["process_peak_kib"] for r in rows if "process_peak_kib" in r]
    return {
        "images": len(rows),
        "targets": counts["targets"],
        "intact": counts["intact"],
        "exact": counts["exact"],
        "wrong": counts["wrong"],
        "partial": counts["partial"],
        "bad_parts": counts["bad_parts"],
        "alert_wrong": counts["alert_wrong"],
        "alert_exact": counts["alert_exact"],
        "seconds": round(seconds, 4),
        "MiB_per_s": round(sum(r["size"] for r in rows) / 2**20 / seconds, 3),
        "peak_kib": max(peaks) if peaks else None,
        **dict(sorted(counts.items())),
    }


def tables(rows):
    groups = defaultdict(list)
    by_tool = defaultdict(list)
    paired = defaultdict(dict)
    for row in rows:
        tool, case = row["tool"], row["case"]
        groups[case, tool].append(row)
        if case != "copies" and tool not in ("repeat", "index"):
            by_tool[tool].append(row)
            paired[row["volume"]][tool] = row
    if (
        len(paired) != 83
        or len(rows) != 313
        or any(len(v) != 3 for v in paired.values())
    ):
        raise ValueError("Incomplete wave")
    differences = {}
    for other in ("photorec", "baseline"):
        pairs = defaultdict(lambda: [0, 0])
        for tools in paired.values():
            a, b = tools["review"], tools[other]
            if (a["hash"], a["group"], a["counts"]["intact"]) != (
                b["hash"],
                b["group"],
                b["counts"]["intact"],
            ):
                raise ValueError("Unpaired input")
            pair = pairs[a["group"]]
            pair[0] += a["counts"]["exact"] - b["counts"]["exact"]
            pair[1] += a["counts"]["intact"]
        differences[other] = interval(pairs)
    scenarios = [
        {"case": case, "tool": tool, **aggregate(series)}
        for (case, tool), series in sorted(groups.items())
    ]
    overall = {t: aggregate(series) for t, series in sorted(by_tool.items())}
    return scenarios, {"overall": overall, "paired_points": differences}


def peak(path, tool):
    r = load(path)
    if not r["same"] or r["tool"] != tool or r["peak_kib"] <= 0:
        raise ValueError("Cannot attribute memory to this run")
    return r["peak_kib"]


def report(root, out):
    out.mkdir(parents=True, exist_ok=True)
    trials = []
    for path in sorted((root / "observations").glob("*.json")):
        row = load(path)
        if "failure" in row:
            raise ValueError(
                "Tool failed. Retain records and investigate before aggregation."
            )
        if row["case"] != "copies" and row["tool"] in (
            "review",
            "baseline",
            "photorec",
        ):
            row["process_peak_kib"] = peak(root / "profile" / path.name, row["tool"])
        trials.append(row)
    diagnostics = audit(trials, load(root / "seal.json"))
    scenarios, summary = tables(trials)
    summary["index_followup"] = diagnostics
    per_source = defaultdict(list)
    for r in trials:
        if r["case"] != "copies" and r["tool"] in ("review", "baseline", "photorec"):
            per_source[r["group"].split("-")[0], r["tool"]].append(r)
    write(
        out / "sources.csv",
        [
            {"source": source, "tool": tool, **aggregate(rows)}
            for (source, tool), rows in sorted(per_source.items())
        ],
    )
    native = {
        r["volume"]: r
        for r in trials
        if r["case"] == "variable" and r["tool"] == "review"
    }
    for group, case, volume in load(root / "solvers/index.json"):
        control = native[volume]
        test = load(root / "solvers" / (volume + ".json"))["calls-beam-42"]
        if (
            group != control["group"]
            or case != control["case"]
            or any(
                test["counts"].get(k, 0) != control["counts"].get(k, 0)
                for k in ("exact", "wrong", "partial")
            )
        ):
            raise ValueError("Shared beam and blind reader disagree")
    records, contrasts = solvers(root / "solvers")
    summary["solver_beam_minus_other_points"] = contrasts
    raw = []
    for path in sorted((root / "nist").glob("L*.json")):
        r = load(path)
        (profile,) = list((root / "profile").glob("*-" + path.name))
        raw.append(
            {k: r[k] for k in ("level", "tool", "targets", "exact", "extra")}
            | {"seconds": round(r["seconds"], 4), "peak_kib": peak(profile, r["tool"])}
        )
    if len(raw) != 12:
        raise ValueError("Incomplete graphics cases")
    write(out / "nist.csv", raw)
    write(out / "scenarios.csv", scenarios)
    write(out / "solvers.csv", records)
    save(out / "summary.json", summary)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    report(**vars(p.parse_args()))
