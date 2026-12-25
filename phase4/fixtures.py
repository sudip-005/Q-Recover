"""Create harder development volumes and a distinct, previously unused evaluation."""

import argparse
import json
import random
from itertools import combinations, pairwise
from pathlib import Path

from benchmark.followup import FOLLOWUP, SPLITS, exclusions
from benchmark.layouts import clusters, transfer, verify_map
from benchmark.photos import digest
from benchmark.pilot import save
from benchmark.robust import make_group, select
from benchmark.volume import BLOCK, allocated, bitmap, format_volume

SEED = 410923


def scattered(template, folder, keys, photos, seed, *, variable=False):
    """Shuffle *all* runs together. Every file can require backward jumps."""
    rng = random.Random(seed)
    data = [(keys / (p["sha256"] + ".jpg")).read_bytes() for p in photos]
    rows = [[None] * clusters(len(d)) for d in data]
    pieces = []
    for i, row in enumerate(rows):
        count = rng.randint(2, min(6, len(row))) if variable else 4
        cuts = [0, *sorted(rng.sample(range(1, len(row)), count - 1)), len(row)]
        pieces.extend((i, a, b) for a, b in pairwise(cuts))
    rng.shuffle(pieces)
    raw = bytearray(template.read_bytes())
    bits = bitmap(template)
    cursor = 1
    for i, a, b in pieces:
        while any(allocated(bits, k) for k in range(cursor, cursor + b - a + 1)):
            cursor += 1
        rows[i][a:b] = range(cursor, cursor + b - a)
        cursor += b - a
        # Some nonzero guards contain accidental end markers.
        if rng.random() < 0.5:
            gap = bytearray(rng.randbytes(BLOCK))
            if rng.random() < 0.5:
                gap[8:10] = b"\xff\xd9"
            raw[cursor * BLOCK : (cursor + 1) * BLOCK] = gap
        cursor += rng.randint(1, 3)
    verify_map(rows, list(map(len, data)), bits)
    transfer(raw, "scatter", rows, data, write=True)
    transfer(raw, "scatter", rows, data)
    name = digest(seed.encode())[:20] + ".img"
    with (folder / name).open("xb") as f:
        f.write(raw)
    return {
        "name": name,
        "case": "variable" if variable else "scatter",
        "image_sha256": digest(raw),
        "targets": [{"clusters": row, "damaged": []} for row in rows],
    }


def verify_groups(groups):
    """Refuse shared originals, near-duplicates or shared volumes across groups."""
    seen = set()
    photos = []
    for group in groups:
        for entry in group["images"]:
            if entry["image_sha256"] in seen:
                raise ValueError("Repeated volume")
            seen.add(entry["image_sha256"])
        photos.extend(group["photos"])
    for a, b in combinations(photos, 2):
        if (
            a["sha256"] == b["sha256"]
            or a["pixel_hash"] == b["pixel_hash"]
            or (a["dhash"] ^ b["dhash"]).bit_count() <= 5
        ):
            raise ValueError("Photo overlap")


def groups(root, sources):
    seal = json.loads((root / "seal.json").read_text())
    for source in sources:
        for i in range(0, 40, 10):
            name = f"{source}-{i}.json"
            blob = (root / "private" / name).read_bytes()
            if digest(blob) != seal[name]:
                raise ValueError("Changed manifest")
            yield source, i, json.loads(blob)


def pilot_groups(pilot):
    groups = json.loads((pilot / "private/manifest.json").read_text())["groups"]
    return [g for g in groups if g["split"] in ("train", "validation")]


def build(archives, pilot, previous, followups, output):
    # No selection from the Caltech reserve or the Phase 7 partition.
    prior = exclusions(previous)
    for root in followups:
        prior.extend(exclusions(root, SPLITS))
    dev = pilot_groups(pilot)
    prior.extend(p for g in dev for p in g["photos"])
    verify_groups([{"photos": prior, "images": []}])
    output.mkdir(parents=True, exist_ok=False)
    keys = output / "private"
    keys.mkdir(mode=0o700)
    template = keys / "blank.img"
    format_volume(template)
    for source, i, g in groups(previous, SPLITS):
        folder = output / "development"
        folder.mkdir(exist_ok=True)
        entry = scattered(
            template,
            folder,
            previous / "private",
            g["photos"],
            f"development/{source}/{i}",
        )
        save(keys / f"dev-{source}-{i}.json", entry)
    for source in SPLITS:
        filename = source + ".tgz"
        photos = select(archives / filename, keys, prior, seed=SEED)
        folder = output / "inputs" / source
        folder.mkdir(parents=True)
        for i in range(0, 40, 10):
            batch = photos[i : i + 10]
            g = make_group(
                template, keys, folder, batch, i, filename, seed_id=SEED, cases=FOLLOWUP
            )
            g["images"].append(
                scattered(template, folder, keys, batch, f"{SEED}/{source}/{i}")
            )
            save(keys / f"{source}-{i}.json", g)
    save(
        output / "seal.json",
        {p.name: digest(p.read_bytes()) for p in sorted(keys.glob("*.json"))},
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("archives", "pilot", "previous", "output"):
        p.add_argument(name, type=Path)
    p.add_argument("--exclude", nargs="+", required=True, type=Path)
    a = p.parse_args()
    build(a.archives, a.pilot, a.previous, a.exclude, a.output)
