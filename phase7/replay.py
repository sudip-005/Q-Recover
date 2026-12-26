"""Replay reviewed placements and compare file digests against archived decisions."""

import argparse
import json
from collections import Counter
from pathlib import Path

from benchmark.pilot import save

from .fixtures import items, verified
from .run import measure
from .score import score


def decisions(row):
    return {
        r["header"]: (
            r["status"],
            r.get("sha256"),
            r.get("warning", False),
            r["extents"],
        )
        for r in row["report"]["outputs"]
    }


def replay(wave, evidence, out):
    out.mkdir(parents=True, mode=0o700, exist_ok=False)
    inventory = json.loads((evidence / "inventory.json").read_bytes())
    counts = Counter()
    for item in items(wave, evidence / "seal.json"):
        _, image, keys, _, e = item
        verified(image, e["image_sha256"])
        path = "observations/" + image.stem + "-review.json"
        previous = json.loads(verified(evidence / path, inventory[path]))
        if previous["hash"] != e["image_sha256"]:
            raise ValueError("Unpaired replay")
        folder = out / image.stem
        timing = measure(image, keys, folder, "review")
        if "failure" in timing:
            raise ValueError(timing["failure"])
        current = score(item, folder, "review")
        before, after = decisions(previous), decisions(current)
        changed = [
            h
            for h in sorted(before.keys() | after.keys())
            if before.get(h) != after.get(h)
        ]
        save(
            folder / "compared.json",
            {"counts": current["counts"], "changed": changed, "case": e["case"]},
        )
        counts.update(images=1, changed=len(changed), decisions=len(after))
        if e["case"] != "copies":
            counts.update(current["counts"])
    save(out / "totals.json", counts)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("wave", "evidence", "out"):
        p.add_argument(k, type=Path)
    replay(**vars(p.parse_args()))
