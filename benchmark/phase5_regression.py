"""Replay the two historical false completes and check all Phase 5 outputs."""

import argparse
import json
from pathlib import Path

from benchmark.photos import digest
from phase5.evaluate import evaluate
from phase5.reader import BLOCK, label, runs

# Offline audit coordinates only. The reader never imports this module.
REGRESSIONS = (
    ("new", "pets-11", 442368, "invalid_xmp"),
    ("seen", "imagenette-9", 176128, "competing_header"),
)


def check(out):
    rows = json.loads((out / "index.json").read_text())
    if len(rows) != len(REGRESSIONS):
        raise ValueError("Incomplete regression cohort")
    reasons = {}
    for group, case, volume in rows:
        if group in reasons or case != "sector":
            raise ValueError("Unexpected regression volume")
        _, _, header, reason = next(r for r in REGRESSIONS if r[1] == group)
        results = json.loads((out / (volume + ".json")).read_text())
        for config in runs():
            row = results[label(config)]
            stats = row["counts"]
            files = [r for r in row["outputs"] if r["header"] == header]
            if (
                stats["wrong"]
                or stats.get("impure_partial")
                or len(files) != 1
                or files[0]["status"] != "partial"
                or files[0]["extents"] != [[header, BLOCK]]
            ):
                raise ValueError(f"Unsafe export on {group} for {config}")
        reasons[group] = {
            "configurations": len(results),
            "verified_partials": len(results),
            "reason": reason,
            "explicit_vetoes": sum(
                r.get("reason") == reason
                for row in results.values()
                for r in row["outputs"]
                if r["header"] == header
            ),
        }
    return reasons


def replay(root, out):
    items = []
    keys = root / "private"
    seal = json.loads((root / "seal.json").read_text())
    for split, group, _, _ in REGRESSIONS:
        name = f"{split}-{group}.json"
        blob = (keys / name).read_bytes()
        if digest(blob) != seal[name]:
            raise ValueError("Audit manifest changed")
        g = json.loads(blob)
        e = next(e for e in g["images"] if e["case"] == "sector")
        items.append((group, root / split / group / e["name"], keys, g["photos"], e))
    evaluate(items, out, 2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--audit", type=Path)
    args = parser.parse_args()
    if args.audit:
        replay(args.audit, args.out)
    print(json.dumps(check(args.out), indent=2))
