"""Screen independent blind outputs before testing a separate trusted-index mode."""

import argparse
import json
import math
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from benchmark.pilot import save
from phase4.prefix_eval import verify
from phase5.reader import MODELS

from .catalog import Catalog, make_index, salvage, sha
from .collect import RESULTS as EARLIER
from .collect import isolated_report
from .fixtures import cohort
from .fixtures61 import RESULTS, items


def audit_one(job):
    item, out = job
    group, image, keys, photos, entry = item
    raw = image.read_bytes()
    with isolated_report(item, out, screening=True) as (folder, score, report):
        # Only the independent scorer has originals. Both search and visual
        # screening have already finished before the optional index is built.
        paths = [keys / (p["sha256"] + ".jpg") for p in photos]
        catalog = Catalog(make_index(paths))
        refs = {
            t["clusters"][0] * 4096: path.read_bytes()
            for t, path in zip(entry["targets"], paths, strict=True)
        }
        matches = []
        c = Counter()
        for r in report["outputs"]:
            if r["status"] == "rejected":
                continue
            header = r["header"]
            ref = refs.get(header, b"")
            payload = (folder / r["name"]).read_bytes()
            partial = r["status"] == "partial"
            kind, gaps = catalog.match(payload, partial=partial)
            c[kind] += 1
            if partial:
                if kind == "prefix":
                    c["wrong_prefix"] += int(not ref.startswith(payload))
                continue
            exact = header not in score["wrong"]
            if exact != (ref == payload):
                raise ValueError("Inconsistent full-file labels")
            matches.append({"header": header, "exact": exact, "screen": r["screen"]})
            if kind == "exact":
                c["wrong_full"] += int(not exact)
            if not exact:
                c["wrong_candidate_bytes"] += len(payload)
            if kind == "localized":
                for part in salvage(payload, r["extents"], header, gaps):
                    a, n = part["file_offset"], part["bytes"]
                    data = b"".join(raw[i : i + k] for i, k in part["extents"])
                    if data != payload[a : a + n] or sha(data) != part["sha256"]:
                        raise ValueError("Wrong source copy")
                    c["wrong_range"] += int(data != ref[a : a + n])
                    c["range_bytes"] += n
                    c["ranges"] += 1
    counts = score["counts"]
    return {
        "group": group,
        "case": entry["case"],
        "image": entry["image_sha256"],
        "counts": {
            k: counts.get(k, 0)
            for k in (
                "targets",
                "intact",
                "damaged",
                "exact",
                "wrong",
                "partial",
                "impure_partial",
                "no_export",
            )
        },
        "catalog": dict(c),
        "complete": matches,
    }


def cutoff(rows):
    values = sorted(
        e["screen"]["score"]
        for r in rows
        if r["case"] == "clean"
        for e in r["complete"]
        if e["exact"] and e["screen"]["score"] is not None
    )
    if len(values) < 100 or not all(math.isfinite(x) and x >= 0 for x in values):
        raise ValueError("Insufficient valid controls")
    return values[math.ceil(0.99 * len(values)) - 1], len(values)


def summarize(rows, threshold):
    counts = Counter()
    checked = Counter()
    controls = {
        (r["group"], e["header"]): e["screen"]["score"]
        for r in rows
        if r["case"] == "clean"
        for e in r["complete"]
        if e["exact"]
    }
    result = {}
    for case in sorted({r["case"] for r in rows}):
        counts.clear()
        checked.clear()
        for r in rows:
            if r["case"] != case:
                continue
            counts.update(r["counts"])
            checked.update(r["catalog"])
            for e in r["complete"]:
                value = e["screen"]["score"]
                if value is None:
                    counts["unscored"] += 1
                elif value > threshold:
                    counts["false_alarms" if e["exact"] else "caught"] += 1
                    other = controls.get((r["group"], e["header"]))
                    if not e["exact"] and other is not None and other <= threshold:
                        counts["new_warning_vs_control"] += 1
                else:
                    counts["quiet_exact" if e["exact"] else "quiet_wrong"] += 1
        for k in (
            "unscored",
            "false_alarms",
            "caught",
            "new_warning_vs_control",
            "quiet_wrong",
            "quiet_exact",
        ):
            counts[k] += 0
        result[case] = {"blind": dict(counts), "catalog": dict(checked)}
    return result


def run(root, out, arm, jobs, lock=RESULTS / "lock.json", seal=RESULTS / "seal.json"):
    verify(MODELS)
    if arm == "replay":
        trials = [
            t
            for t in cohort(root, EARLIER / "seal.json", "test")
            if t[-1]["case"] == "bit_error"
        ]
    else:
        trials = items(root, arm, seal)
    if arm != "validation":
        policy = json.loads(lock.read_bytes())
        if policy["seal"] != sha(seal.read_bytes()) or policy["screen"] != sha(
            Path(__file__).with_name("screen.py").read_bytes()
        ):
            raise ValueError("Changed trial or detector")
    out.mkdir(parents=True, exist_ok=False, mode=0o700)
    with ProcessPoolExecutor(jobs) as pool:
        rows = []
        for r in pool.map(audit_one, [(t, out) for t in trials]):
            rows.append(r)
            print(arm, len(rows), len(trials), flush=True)
    if len({r["image"] for r in rows}) != len(rows):
        raise ValueError("Duplicate images")
    save(out / "records.json", rows)
    if arm == "validation":
        threshold, n = cutoff(rows)
        policy = {
            "cutoff": threshold,
            "count": n,
            "seal": sha(seal.read_bytes()),
            "screen": sha(Path(__file__).with_name("screen.py").read_bytes()),
            "validation_records": sha((out / "records.json").read_bytes()),
        }
        save(out / "lock.json", policy)
    save(out / "summary.json", summarize(rows, policy["cutoff"]))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("arm", choices=("validation", "confirmation", "replay"))
    for k in ("root", "out"):
        p.add_argument(k, type=Path)
    p.add_argument("--jobs", type=int, default=4)
    p.add_argument("--seal", type=Path, default=RESULTS / "seal.json")
    p.add_argument("--lock", type=Path, default=RESULTS / "lock.json")
    run(**vars(p.parse_args()))
