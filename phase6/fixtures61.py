"""New paired trials for blind corruption screening. No reserve photo is needed."""

import argparse
import json
import random
from pathlib import Path

from baseline.carve import scan_offset
from benchmark.followup import SPLITS
from benchmark.photos import digest
from benchmark.pilot import save
from benchmark.robust import select
from benchmark.volume import BLOCK, format_volume
from phase4.fixtures import scattered, verify_groups
from phase5.fixtures import history

from .fixtures import PER_SOURCE
from .fixtures import SEED as EARLIER

SEED = 619241
ARMS = {"validation": 80, "confirmation": 160}
CASES = ("clean", "single", "burst")
RESULTS = Path(__file__).resolve().parents[1] / "results/phase61"


def exclusions(archives, pilot, roots, keys):
    prior = history(archives, pilot, roots, keys)
    for n in PER_SOURCE.values():
        for src in SPLITS:
            for _ in range(n // 40):
                select(archives / (src + ".tgz"), keys, prior, seed=EARLIER)
    if len(prior) != 2295:
        raise ValueError("Incomplete history")
    return prior


def change(clean, folder, keys, batch, seed, case):
    raw = bytearray((folder / clean["name"]).read_bytes())
    rng = random.Random(seed + "/" + case)
    damage = set(rng.sample(range(10), 6))
    targets = []
    for i, (p, t) in enumerate(zip(batch, clean["targets"], strict=True)):
        damaged = []
        if i in damage:
            ref = (keys / (p["sha256"] + ".jpg")).read_bytes()
            start = scan_offset(ref)
            if not start:
                raise ValueError("Missing JPEG scan")
            # Match Phase 6 for single flips. A separate stress arm allows
            # the first cluster and changes three distinct bits within 16 bytes.
            start = max(start, BLOCK) if case == "single" else start
            n = 1 if case == "single" else 16
            pos = rng.randrange(start, len(ref) - n - 1)
            for bit in rng.sample(range(8 * n), 1 if case == "single" else 3):
                k, b = divmod(pos + bit // 8, BLOCK)
                damaged.append(k)
                raw[t["clusters"][k] * BLOCK + b] ^= 1 << (bit % 8)
        targets.append(dict(t, damaged=sorted(set(damaged))))
    name = digest((seed + "/" + case).encode())[:20] + ".img"
    with (folder / name).open("xb") as f:
        f.write(raw)
    return {"name": name, "case": case, "targets": targets, "image_sha256": digest(raw)}


def build(archives, pilot, roots, out):
    out.mkdir(parents=True, mode=0o700, exist_ok=False)
    keys = out / "private"
    keys.mkdir(mode=0o700)
    blank = keys / "blank.img"
    format_volume(blank)
    prior = exclusions(archives, pilot, roots, keys)
    groups = [{"photos": list(prior), "images": []}]
    for arm, count in ARMS.items():
        for src in SPLITS:
            photos = []
            for _ in range(count // 40):
                photos.extend(select(archives / (src + ".tgz"), keys, prior, seed=SEED))
            for i in range(0, count, 10):
                batch = photos[i : i + 10]
                group = f"{arm}-{src}-{i}"
                seed = f"{SEED}/{group}"
                folder = out / "inputs" / group
                folder.mkdir(parents=True)
                clean = scattered(blank, folder, keys, batch, seed, variable=True)
                clean["case"] = "clean"
                images = [clean] + [
                    change(clean, folder, keys, batch, seed, c) for c in CASES[1:]
                ]
                g = {"photos": batch, "images": images}
                groups.append(g)
                save(keys / (group + ".json"), g)
                print(group, flush=True)
    verify_groups(groups)
    save(
        out / "seal.json",
        {p.name: digest(p.read_bytes()) for p in sorted(keys.glob("*.json"))},
    )


def items(root, arm, seal=RESULTS / "seal.json"):
    names = {
        f"{a}-{s}-{i}.json": a
        for a, n in ARMS.items()
        for s in SPLITS
        for i in range(0, n, 10)
    }
    hashes = json.loads(seal.read_bytes())
    if (
        arm not in ARMS
        or set(names) != set(hashes)
        or (root / "seal.json").read_bytes() != seal.read_bytes()
    ):
        raise ValueError("Changed partition or seal")
    groups = []
    jobs = []
    for name, a in names.items():
        keys = root / "private"
        path = keys / name
        blob = path.read_bytes()
        if digest(blob) != hashes[name]:
            raise ValueError("Changed trial group")
        g = json.loads(blob)
        groups.append(g)
        if len(g["photos"]) != 10 or tuple(e["case"] for e in g["images"]) != CASES:
            raise ValueError("Incomplete trial")
        if a != arm:
            continue
        for e in g["images"]:
            image = root / "inputs" / path.stem / e["name"]
            if image.name != e["name"] or len(e["targets"]) != 10:
                raise ValueError("Invalid volume")
            jobs.append((path.stem, image, keys, g["photos"], e))
    verify_groups(groups)
    return jobs


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("archives", "pilot", "out"):
        p.add_argument(name, type=Path)
    p.add_argument("roots", nargs=6, type=Path)
    build(**vars(p.parse_args()))
