"""Check original record digests, reproduce the audit tables, bootstrap whole photo groups."""

import argparse
import json
import math
from collections import Counter
from pathlib import Path

import numpy as np

from .audit61 import cutoff, summarize
from .catalog import sha
from .fixtures61 import ARMS, CASES, RESULTS, SPLITS
from .report import write_csv
from .warning import warning_limit


def grouped(rows):
    table = []
    for group in sorted({r["group"] for r in rows}):
        batch = [r for r in rows if r["group"] == group]
        counts = Counter()
        for case, metrics in summarize(batch, warning_limit()).items():
            b = metrics["blind"]
            counts.update(b)
            c = metrics["catalog"]
            counts["localized"] += c.get("localized", 0)
            counts["range_bytes"] += c.get("range_bytes", 0)
            if case != "clean":
                counts["damaged_wrong"] += b["wrong"]
                counts["damaged_caught"] += b["caught"]
        table.append({"group": group, **counts})
    return table


def intervals(rows):
    rng = np.random.default_rng(610907)
    keys = ["damaged_caught", "damaged_wrong", "false_alarms", "exact"]
    totals = np.zeros((10000, len(keys)))
    for source in SPLITS:
        arr = np.array(
            [[r[k] for k in keys] for r in rows if r["group"].split("-")[1] == source]
        )
        ids = rng.integers(0, len(arr), size=(len(totals), len(arr)))
        totals += arr[ids].sum(axis=1)
    return {
        name: np.quantile(totals[:, i] / totals[:, i + 1], [0.025, 0.975]).tolist()
        for i, name in [(0, "detection_on_bit_workloads"), (2, "false_alarm_on_exact")]
    }


def check(root, out):
    limit = warning_limit()
    registered = json.loads((RESULTS / "records.json").read_bytes())
    lock = json.loads((RESULTS / "lock.json").read_bytes())
    seen = set()
    for arm in ("validation", "confirmation", "replay"):
        blob = (root / arm / "records.json").read_bytes()
        if sha(blob) != registered[arm]:
            raise ValueError("Changed audit data")
        rows = json.loads(blob)
        names = {"test" if arm == "replay" else arm}
        cases = CASES if arm != "replay" else ("bit_error",)
        expected = {
            (f"{a}-{src}-{i}", case)
            for a in names
            for src in SPLITS
            for i in range(0, ARMS.get(arm, 80), 10)
            for case in cases
        }
        for r in rows:
            key = r["group"], r["case"]
            if key not in expected or r["image"] in seen:
                raise ValueError("Duplicate group or image")
            expected.remove(key)
            seen.add(r["image"])
            c = r["counts"]
            es = r["complete"]
            if (
                len(es) != c["wrong"] + c["exact"]
                or len({e["header"] for e in es}) != len(es)
                or sum(e["exact"] for e in es) != c["exact"]
                or any(
                    e["screen"]["score"] is not None
                    and not math.isfinite(e["screen"]["score"])
                    for e in es
                )
            ):
                raise ValueError("Invalid score records")
        if expected or summarize(rows, limit) != json.loads(
            (RESULTS / (arm + ".json")).read_bytes()
        ):
            raise ValueError("Audit totals disagree")
        if arm == "validation" and (
            cutoff(rows) != (limit, lock["count"])
            or lock["validation_records"] != registered[arm]
        ):
            raise ValueError("Unreproducible warning cutoff")
        if arm == "confirmation":
            table = grouped(rows)
    out.mkdir(parents=True, exist_ok=False)
    write_csv(out / "groups.csv", table)
    (out / "intervals.json").write_text(json.dumps(intervals(table), indent=2) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    check(**vars(p.parse_args()))
