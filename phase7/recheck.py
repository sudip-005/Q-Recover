"""Recheck the independent index reader and compare it with blind review."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from benchmark.pilot import digest, save
from benchmark.score import verify_copy
from benchmark.volume import BLOCK, allocated, bitmap
from phase6.catalog import make_index

from .fixtures import items, verified
from .run import measure
from .score import check_damage, score, truth_for


def camera_items(root):
    seal = json.loads((root / "seal.json").read_bytes())
    keys = root / "private"
    groups = json.loads(verified(keys / "groups.json", seal["manifest"]))
    tags = [p["model"] for g in groups.values() for p in g["photos"]]
    if not all(tags) or len(set(tags)) != len(tags) or len(tags) != seal["photos"]:
        raise ValueError("Repeated or missing model")
    for group, g in groups.items():
        verified(keys / (group + ".json"), g["catalog"])
        if [r["case"] for r in g["images"]] != ["variable", "single"]:
            raise ValueError("Missing paired trial")
        for entry in g["images"]:
            yield (
                group,
                root / "inputs" / group / entry["name"],
                keys,
                g["photos"],
                entry,
            )


def check_index(item, folder, inventory):
    _, image, keys, photos, entry = item
    raw = verified(image, entry["image_sha256"])
    refs = truth_for(keys, photos, entry)
    bits = bitmap(image)
    check_damage(raw, bits, refs, entry["case"])
    targets = {digest(data): (header, data, t) for header, (data, t) in refs.items()}
    report = json.loads((folder / "report.json").read_bytes())
    if (
        report["source_sha256"] != digest(raw)
        or report["inventory_sha256"] != digest(inventory)
        or sorted(targets) != sorted(r["reference"] for r in report["outputs"])
        or len(targets) != len(photos)
    ):
        raise ValueError("Inconsistent reference set")
    counts = Counter(images=1, targets=len(targets))
    owners = {}
    names = {"report.json"}
    for r in report["outputs"]:
        key = r["reference"]
        h, data, t = targets[key]
        counts["damaged" if t["damaged"] else "intact"] += 1
        counts[r["status"]] += 1
        end = 0
        total = 0
        for part in r["parts"]:
            name = part["name"]
            if name in names or Path(name).name != name or (folder / name).is_symlink():
                raise ValueError("Invalid export")
            names.add(name)
            payload = verified(folder / name, part["sha256"])
            pos = part["file_offset"]
            verify_copy(raw, dict(part, header=part["extents"][0][0]), payload)
            if (
                pos < end
                or not payload
                or data[pos : pos + len(payload)] != payload
                or part["bytes"] != len(payload)
            ):
                raise ValueError("Incorrect recovered interval")
            end = pos + len(payload)
            total += len(payload)
            for a, n in part["extents"]:
                for i in range(a // BLOCK, (a + n - 1) // BLOCK + 1):
                    if allocated(bits, i) or owners.setdefault(i, key) != key:
                        raise ValueError("Invalid cluster claim")
                # Compare each physical sector with the independent map.
                for step in range(0, n, 512):
                    expected = (
                        t["clusters"][(pos + step) // BLOCK] * BLOCK
                        + (pos + step) % BLOCK
                    )
                    if expected != a + step:
                        counts["other_offsets"] += 1
                pos += n
        full = r["status"] in ("complete", "verified_bytes")
        if full != (total == len(data)) or (total == 0) != (r["status"] == "withheld"):
            raise ValueError("Inconsistent status")
        if full:
            counts["exact"] += 1
            counts["at_header"] += int(r["parts"][0]["extents"][0][0] == h)
        if t["damaged"]:
            counts["damaged_size"] += len(data)
            counts["damaged_saved"] += total
    if names != {p.name for p in folder.iterdir()}:
        raise ValueError("Unreported export")
    return dict(counts)


def evaluate(root, out, seal=None):
    jobs = list(items(root, seal)) if seal else list(camera_items(root))
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    totals = defaultdict(Counter)
    for item in jobs:
        group, image, keys, photos, e = item
        if e["case"] == "copies":
            continue
        verified(image, e["image_sha256"])
        base = out / image.stem
        log = {"case": e["case"], "group": group}
        if not seal:
            folder = base / "review"
            measure(image, keys, folder, "review")
            log["blind"] = score(item, folder, "review")["counts"]
            totals[e["case"] + "-blind"].update(log["blind"])
        inventory = make_index(
            [
                keys / (t.get("ref", p["sha256"]) + ".jpg")
                for p, t in zip(photos, e["targets"], strict=True)
            ]
        )
        catalog = out / (image.stem + ".index")
        catalog.write_bytes(inventory)
        result = measure(image, keys, base / "direct", "direct", catalog)
        if "failure" in result:
            raise ValueError(result["failure"])
        log["direct"] = check_index(item, base / "direct/files", inventory)
        totals[e["case"] + "-direct"].update(log["direct"])
        save(base / "outcome.json", log)
    save(out / "totals.json", totals)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument(
        "--seal", type=Path, help="Earlier wave replay instead of the new tagged cohort"
    )
    evaluate(**vars(p.parse_args()))
