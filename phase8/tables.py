"""Recompute the paper tables from public counts. Only NumPy is required."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

RESULTS = Path(__file__).resolve().parents[1] / "results"
ENGINES = {"review": "Q-Recover", "baseline": "Phase 3", "photorec": "PhotoRec 7.2"}
FIELDS = [
    "source",
    "group",
    "tool",
    "images",
    "targets",
    "intact",
    "exact",
    "full",
    "wrong",
    "partial",
    "withheld",
    "nanoseconds",
    "peak_kib",
]
STRATA = {"caltech": 2, "flowers": 3, "imagenette": 8, "pets": 8}


def load(path):
    return json.loads(path.read_bytes())


def groups(path):
    out = defaultdict(dict)
    with path.open(newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != FIELDS:
            raise ValueError("Changed columns")
        for row in reader:
            source, idx, tool = row["source"], int(row["group"]), row["tool"]
            g = out[source, idx]
            if tool not in ENGINES or tool in g or None in row:
                raise ValueError("Unexpected or repeated method")
            n = {key: int(row[key]) for key in FIELDS[3:]}
            if (
                min(n.values()) < 0
                or not n["intact"] <= n["targets"]
                or n["exact"] > n["intact"]
                or n["exact"] + n["wrong"] != n["full"]
                or not n["images"]
                or not n["nanoseconds"]
                or not n["peak_kib"]
                or n["withheld"] != (n["full"] if tool == "review" else 0)
            ):
                raise ValueError("Inconsistent counts or unverified approval")
            g[tool] = n
    if set(out) != {(s, i + 1) for s, n in STRATA.items() for i in range(n)}:
        raise ValueError("Unexpected trial groups")
    for g in out.values():
        if (
            set(g) != set(ENGINES)
            or len({(r["images"], r["targets"], r["intact"]) for r in g.values()}) != 1
        ):
            raise ValueError("Unpaired group")
    return out


def paired(data, other):
    """Stratified paired group bootstrap, using the historical random stream."""
    rng = np.random.default_rng(712026)
    draws = np.zeros((10000, 2))
    delta = total = 0
    for source, size in STRATA.items():
        block = []
        for i in range(1, size + 1):
            g = data[source, i]
            pair = g["review"]["exact"] - g[other]["exact"], g["review"]["intact"]
            delta += pair[0]
            total += pair[1]
            block.append(pair)
        draws += np.asarray(block)[rng.integers(size, size=(len(draws), size))].sum(
            axis=1
        )
    if (draws[:, 1] <= 0).any():
        raise ValueError("Empty bootstrap denominator")
    lo, hi = np.quantile(100 * draws[:, 0] / draws[:, 1], [0.025, 0.975])
    return {
        "points": round(100 * delta / total, 4),
        "low": round(float(lo), 4),
        "high": round(float(hi), 4),
    }


def comparison(data, summary):
    lines = [
        "## 1. Recovery from the same 83 volumes",
        "",
        "| Reader | Exact / intact | Exact / all | Wrong full | Partial | Wall s | Peak MiB |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for key, title in ENGINES.items():
        c = Counter()
        for g in data.values():
            c.update(g[key])
        c["peak_kib"] = max(g[key]["peak_kib"] for g in data.values())
        c["seconds"] = round(c.pop("nanoseconds") / 1e9, 4)
        if any(summary["overall"][key].get(k, 0) != v for k, v in c.items()):
            raise ValueError("Group sums disagree with primary results")
        if (c["images"], c["intact"], c["targets"]) != (83, 743, 935):
            raise ValueError("Wrong primary denominators")
        lines.append(
            f"| {title} | {c['exact']}/{c['intact']} ({100 * c['exact'] / c['intact']:.2f}%) | {c['exact']}/{c['targets']} ({100 * c['exact'] / c['targets']:.2f}%) | {c['wrong']} | {c['partial']} | {c['seconds']:.2f} | {c['peak_kib'] / 1024:.2f} |"
        )
    lines += [
        "",
        "The 935 placements include 192 damaged or unavailable instances. The 225 source photos recur across layouts. Timing includes process startup. Each row covers 1,328 MiB.",
        "",
        "| Paired recall gain for Q-Recover | Points | 95% interval |",
        "|---|---:|---:|",
    ]
    for other in ("baseline", "photorec"):
        gain = paired(data, other)
        if gain != summary["paired_points"][other]:
            raise ValueError("Changed paired interval")
        lines.append(
            f"| Against {ENGINES[other]} | {gain['points']:.2f} | {gain['low']:.2f} to {gain['high']:.2f} |"
        )
    lines += [
        "",
        "We resampled 21 paired groups within four collections 10,000 times. The controls with duplicated copies are excluded.",
    ]
    return lines


def solvers(path):
    lines = [
        "## 2. Search with shared candidate graphs",
        "",
        "| Method | Exact out of 160 at 512 calls | Exact out of 160 at 75 ms |",
        "|---|---:|---:|",
    ]
    with path.open(newline="") as f:
        rows = list(csv.DictReader(f))
    records = {(r["regime"], r["method"], int(r["seed"])): r for r in rows}
    if len(rows) != 23 or len(records) != 23:
        raise ValueError("Incomplete or duplicate search rows")
    records.pop(("reference", "phase42", 0))
    for method, label in (
        ("beam", "Beam"),
        ("greedy", "Greedy"),
        ("anneal", "Annealing"),
        ("genetic", "Genetic"),
        ("qiea", "Quantum-inspired"),
    ):
        cells = []
        for regime in ("calls", "time"):
            counts = []
            for seed in [42] if method in ("beam", "greedy") else [42, 43, 44]:
                r = records.pop((regime, method, seed))
                if (
                    int(r["intact"]) != 160
                    or int(r["wrong"])
                    or int(r["bad_prefix"])
                    or int(r["exact"]) + int(r["partial"]) != 160
                ):
                    raise ValueError("Search counts changed")
                counts.append(r["exact"])
            cells.append(", ".join(counts))
        lines.append(f"| {label} | {cells[0]} | {cells[1]} |")
    return lines + [
        "",
        "Three entries give seeds 42, 43 and 44 in order. Search budgets apply per header. The alternatives share a beam confirmation step outside the search budget.",
    ]


def screening(result):
    lines = [
        "## 3. Single-file corruption screening",
        "",
        "| Source | Clean alerts / clean | Failed validation | Previous alerts / decodable errors | Combined alerts / decodable errors | Silent errors |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    sources = result["sources"]
    if set(sources) != set(STRATA) or result["blind_automatic_error_rate"] is not None:
        raise ValueError("Changed cohort or blind policy")
    for name, batch in [*sources.items(), ("Overall", result["overall"])]:
        screen = batch["screen"]
        clean, bit = screen["clean"], screen["single"]
        for arm in ("clean", "single"):
            r = screen[arm]
            if (
                r["inputs"] != r["decodable"] + r["invalid"]
                or r["alerts"] + r["quiet"] != r["decodable"]
                or not 0 <= r["previous"] <= r["alerts"] <= r["decodable"]
                or r["inputs"] != clean["inputs"]
            ):
                raise ValueError("Inconsistent screening counts")
            if name == "Overall" and any(
                r[k] != sum(b["screen"][arm][k] for b in sources.values()) for k in r
            ):
                raise ValueError("Changed screening total")
        if clean["invalid"] or clean["inputs"] != (
            420 if name == "Overall" else 60 if name == "caltech" else 120
        ):
            raise ValueError("Wrong screening denominator")
        lines.append(
            f"| {name.capitalize()} | {clean['alerts']}/{clean['inputs']} | {bit['invalid']} | {bit['previous']}/{bit['decodable']} | {bit['alerts']}/{bit['decodable']} | {bit['quiet']} |"
        )
    return lines + [
        "",
        "The single-file trial is distinct from the fragmented recovery subset and the prior-protection experiment. No blind approvals were issued. Error among approved files is undefined.",
    ]


def render():
    blocks = [
        ["# Q-Recover · Recomputed tables"],
        comparison(
            groups(RESULTS / "phase8/groups.csv"), load(RESULTS / "phase7/summary.json")
        ),
        solvers(RESULTS / "phase7/solvers.csv"),
        screening(load(RESULTS / "phase73/results.json")),
    ]
    return ("\n\n".join("\n".join(b) for b in blocks) + "\n").encode()


def check_tables():
    if render() != (RESULTS / "phase8/TABLES.md").read_bytes():
        raise ValueError("Paper tables differ")
    print("Three public tables and both paired intervals matched.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out", type=Path, help="Write a new Markdown file instead of comparing"
    )
    target = parser.parse_args().out
    if target is None:
        check_tables()
    else:
        with target.open("xb") as stream:
            stream.write(render())
