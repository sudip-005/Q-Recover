"""Produce the paired Phase 4.2 table from offline scorer results."""

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

FIELDS = [
    "images",
    "targets",
    "intact",
    "damaged",
    "exact",
    "wrong",
    "wrong_on_damaged",
    "partial",
    "impure_partial",
    "no_export",
]


def index(path):
    rows = json.loads(path.read_text())
    by_volume = {(r["split"], r["volume"]): r for r in rows}
    if not rows or len(by_volume) != len(rows):
        raise ValueError(f"Missing or duplicate volumes in {path}")
    return by_volume


def compare(before, after, sizes):
    old, new = index(before), index(after)
    if old.keys() != new.keys() or Counter(k[0] for k in new) != sizes:
        raise ValueError("Unmatched volumes or incomplete cohort")
    totals = defaultdict(Counter)
    for key, first in old.items():
        second = new[key]
        if any(first[k] != second[k] for k in ("group", "case", "graph")):
            raise ValueError(f"Different fixtures or candidate graphs for {key}")
        a, b = first["counts"], second["counts"]
        if any(a[k] != b[k] for k in ("targets", "intact", "damaged")):
            raise ValueError(f"Different targets for {key}")
        lost = len(set(second["misses"]) - set(first["misses"]))
        gained = len(set(first["misses"]) - set(second["misses"]))
        if a["exact"] + gained - lost != b["exact"]:
            raise ValueError(f"Inconsistent misses for {key}")
        for case in (first["case"], "all"):
            for revision, counts in (("4.1", a), ("4.2", b)):
                row = totals[key[0], case, revision]
                row.update({k: counts.get(k, 0) for k in FIELDS})
                if revision == "4.2":
                    row.update(lost=lost, gained=gained)
    for group, row in sorted(totals.items()):
        yield [*group, *(row[k] for k in FIELDS), row["lost"], row["gained"]]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("audit_before", "audit_after", "fresh_before", "fresh_after"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    audit = compare(args.audit_before, args.audit_after, {"seen": 120, "new": 120})
    fresh = compare(args.fresh_before, args.fresh_after, {"fresh": 80})
    table = csv.writer(sys.stdout, lineterminator="\n")
    table.writerow(["split", "layout", "revision", *FIELDS, "lost", "gained"])
    table.writerows([*audit, *fresh])
