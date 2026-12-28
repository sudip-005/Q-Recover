"""Build disjoint Phase 6 cohorts. The reader has no access to these manifests."""

import argparse
import json
import random
from pathlib import Path

from baseline.carve import scan_offset
from benchmark.followup import SPLITS
from benchmark.photos import digest
from benchmark.pilot import save
from benchmark.robust import make_group, select
from benchmark.volume import BLOCK, format_volume
from phase4.fixtures import scattered, verify_groups
from phase5.fixtures import churn_entry, damaged, history

SEED = 610547
PER_SOURCE = {"fit": 120, "validation": 80, "test": 80}
CASES = ("mixed_shuffle", "churn", "scatter", "mixed_damage", "bit_error")


def bit_errors(blank, folder, keys, batch, seed):
    """A small change inside entropy data can survive a strict JPEG decoder."""
    e = scattered(blank, folder, keys, batch, seed, variable=True)
    rng = random.Random(seed + "/bit")
    path = folder / e["name"]
    raw = bytearray(path.read_bytes())
    for i in rng.sample(range(len(batch)), 6):
        original = (keys / (batch[i]["sha256"] + ".jpg")).read_bytes()
        start = scan_offset(original)
        if not start or len(original) - 2 <= max(start, BLOCK):
            raise ValueError("Missing scan data")
        pos = rng.randrange(max(start, BLOCK), len(original) - 2)
        k, offset = divmod(pos, BLOCK)
        t = e["targets"][i]
        physical = t["clusters"][k] * BLOCK + offset
        if raw[physical] != original[pos]:
            raise ValueError("Unexpected source mapping")
        raw[physical] ^= 1 << rng.randrange(8)
        t["damaged"] = [k]
    path.write_bytes(raw)
    return dict(e, case="bit_error", image_sha256=digest(raw))


def build(archives, pilot, roots, out):
    out.mkdir(parents=True, mode=0o700, exist_ok=False)
    keys = out / "private"
    keys.mkdir(mode=0o700)
    blank = keys / "blank.img"
    format_volume(blank)
    prior = history(archives, pilot, roots, keys)
    if len(prior) != 1735:
        raise ValueError("Incomplete exclusions")
    print("exclusions", len(prior), flush=True)
    batches = [{"photos": list(prior), "images": []}]
    for arm, count in PER_SOURCE.items():
        for src in SPLITS:
            filename = src + ".tgz"
            photos = []
            for _ in range(count // 40):
                photos.extend(select(archives / filename, keys, prior, seed=SEED))
            for i in range(0, count, 10):
                group = f"{arm}-{src}-{i}"
                folder = out / "inputs" / group
                folder.mkdir(parents=True)
                batch = photos[i : i + 10]
                seed = f"{SEED}/{arm}"
                g = make_group(
                    blank,
                    keys,
                    folder,
                    batch,
                    i,
                    filename,
                    seed_id=seed,
                    cases=CASES[:1],
                )
                g["images"].append(
                    churn_entry(blank, keys, folder, batch, i, filename, seed)
                )
                for case, func in zip(
                    CASES[2:], (scattered, damaged, bit_errors), strict=True
                ):
                    g["images"].append(
                        func(blank, folder, keys, batch, f"{SEED}/{group}/{case}")
                    )
                save(keys / (group + ".json"), g)
                batches.append(g)
                print(group, flush=True)
    verify_groups(batches)
    save(
        out / "seal.json",
        {p.name: digest(p.read_bytes()) for p in sorted(keys.glob("*.json"))},
    )


def cohort(root, seal, arm):
    if arm not in PER_SOURCE or seal.read_bytes() != (root / "seal.json").read_bytes():
        raise ValueError("Unknown partition or changed seal")
    hashes = json.loads(seal.read_text())
    names = [
        f"{a}-{s}-{i}"
        for a, n in PER_SOURCE.items()
        for s in SPLITS
        for i in range(0, n, 10)
    ]
    if set(hashes) != {k + ".json" for k in names}:
        raise ValueError("Incomplete inventory")
    groups = []
    items = []
    for name in names:
        blob = (root / "private" / (name + ".json")).read_bytes()
        if digest(blob) != hashes[name + ".json"]:
            raise ValueError("Changed photo group")
        g = json.loads(blob)
        groups.append(g)
        if len(g["photos"]) != 10 or tuple(e["case"] for e in g["images"]) != CASES:
            raise ValueError("Unexpected workloads")
        for e in g["images"]:
            if (
                len(e["targets"]) != 10
                or Path(e["name"]).name != e["name"]
                or not e["name"].endswith(".img")
            ):
                raise ValueError("Invalid volume")
            if name.startswith(arm + "-"):
                items.append(
                    (
                        name,
                        root / "inputs" / name / e["name"],
                        root / "private",
                        g["photos"],
                        e,
                    )
                )
    verify_groups(groups)
    return items


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("archives", "pilot", "out"):
        p.add_argument(k, type=Path)
    p.add_argument("roots", nargs=6, type=Path)
    build(**vars(p.parse_args()))
