"""Check the private audit bundle and rebuild its aggregate tables."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path

from benchmark.pilot import save

from .check import inventory
from .report import load


def cases(folder, n):
    records = sorted(folder.glob("*/outcome.json"))
    if len(records) != n:
        raise ValueError("Incomplete trial set")
    seen = set()
    totals = defaultdict(Counter)
    for path in records:
        result = load(path)
        tag = (result["case"], result["group"])
        if tag in seen:
            raise ValueError("Repeated group and case")
        seen.add(tag)
        for variant in ("blind", "direct"):
            if variant == "blind" and n == 83:
                continue
            row = result[variant]
            if row["targets"] != row.get("intact", 0) + row.get("damaged", 0):
                raise ValueError("Inconsistent trial size")
            if variant == "direct" and (
                row.get("exact", 0)
                != row.get("complete", 0) + row.get("verified_bytes", 0)
                or row.get("exact", 0) + row.get("partial", 0) + row.get("withheld", 0)
                != row["targets"]
                or row.get("damaged_saved", 0) > row.get("damaged_size", 0)
            ):
                raise ValueError("Inconsistent indexed result")
            if variant == "blind" and row["full"] != row["exact"] + row.get("wrong", 0):
                raise ValueError("Inconsistent blind result")
            totals[tag[0] + "-" + variant].update(row)
    if dict(totals) != load(folder / "totals.json"):
        raise ValueError("Trial totals changed")
    return totals


def verify(root, out):
    if inventory(root) != load(root / "inventory.json"):
        raise ValueError("Evidence changed")
    camera = cases(root / "camera", 8)
    direct = cases(root / "direct", 83)
    replay = Counter()
    for path in sorted((root / "replay").glob("*/compared.json")):
        r = load(path)
        replay.update(images=1, changed=len(r["changed"]))
        if r["case"] != "copies":
            replay.update(r["counts"])
    logged = load(root / "replay/totals.json")
    if replay["images"] != 99 or replay != {
        k: v for k, v in logged.items() if k != "decisions"
    }:
        raise ValueError("Inconsistent review replay")
    nist = {}
    for i in range(6):
        r = load(root / f"nist/L{i}-raw.json")
        if r["level"] != i or r["tool"] != "raw" or r["exact"] != len(r["matches"]):
            raise ValueError("Inconsistent raw trial")
        nist[str(i)] = {k: r[k] for k in ("targets", "exact", "extra")}
    training = load(root / "training.json")
    if set(training) != {m + str(s) for s in (42, 43, 44) for m in ("local", "prefix")}:
        raise ValueError("Missing training trials")
    out.mkdir(exist_ok=False, parents=True)
    save(
        out / "audit.json",
        {
            "camera": camera,
            "direct_replay": direct,
            "blind_replay": logged,
            "raw_replay": nist,
            "development_validation": {k: v["validation"] for k, v in training.items()},
        },
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    verify(**vars(p.parse_args()))
