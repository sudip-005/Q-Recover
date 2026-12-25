"""Create a disjoint evaluation without reading the Phase 7 or Caltech reserves."""

import argparse
import json
import random
from pathlib import Path

from benchmark.followup import SPLITS, exclusions
from benchmark.photos import digest
from benchmark.pilot import save
from benchmark.robust import make_group, select
from benchmark.volume import BLOCK, format_volume
from phase4.acceptance_eval import AUDIT, FRESH, ORIGINAL
from phase4.fixtures import pilot_groups, scattered, verify_groups

SEED = 519037
CASES = ("mixed_shuffle", "sector", "churn", "scatter", "variable", "mixed_damage")
PER_SOURCE = 120


def damaged(template, folder, keys, batch, seed):
    """Only some files are overwritten. Keep their headers and tail portions."""
    e = scattered(template, folder, keys, batch, seed, variable=True)
    rng = random.Random(seed + "/damage")
    image = folder / e["name"]
    raw = bytearray(image.read_bytes())
    for i in rng.sample(range(len(batch)), 4):
        target = e["targets"][i]
        row = target["clusters"]
        k = rng.randrange(1, len(row) - 1)
        length = rng.choice([512, BLOCK])
        start = row[k] * BLOCK + rng.randrange(BLOCK // length) * length
        replacement = rng.randbytes(length)
        if raw[start : start + length] == replacement:
            raise ValueError("Unchanged damage")
        raw[start : start + length] = replacement
        target["damaged"] = [k]
    image.write_bytes(raw)
    return dict(e, case="mixed_damage", image_sha256=digest(raw))


def build(archives, pilot, roots, out):
    out.mkdir(parents=True, mode=0o700, exist_ok=False)
    keys = out / "private"
    keys.mkdir(mode=0o700)
    blank = keys / "blank.img"
    format_volume(blank)
    prior = exclusions(roots[0])
    for root in roots[1:]:
        prior.extend(exclusions(root, SPLITS))
    prior.extend(p for g in pilot_groups(pilot) for p in g["photos"])
    if len(prior) != 775:
        raise ValueError("Incomplete development set")
    for seed, times in ((ORIGINAL, 3), (AUDIT, 3), (FRESH, 2)):
        for src in SPLITS:
            for _ in range(times):
                select(archives / (src + ".tgz"), keys, prior, seed=seed)
    if len(prior) != 1415:
        raise ValueError("Incomplete exclusions")
    previous = prior.copy()
    groups = []
    for src in SPLITS:
        filename = src + ".tgz"
        photos = []
        for _ in range(PER_SOURCE // 40):
            photos.extend(select(archives / filename, keys, prior, seed=SEED))
        folder = out / "inputs" / src
        folder.mkdir(parents=True)
        for j in range(0, PER_SOURCE, 10):
            batch = photos[j : j + 10]
            group = make_group(
                blank, keys, folder, batch, j, filename, seed_id=SEED, cases=CASES[:3]
            )
            for case in CASES[3:]:
                seed = f"{SEED}/{src}/{j}/{case}"
                args = blank, folder, keys, batch, seed
                e = (
                    damaged(*args)
                    if case == "mixed_damage"
                    else scattered(*args, variable=case == "variable")
                )
                group["images"].append(e)
            save(keys / f"{src}-{j}.json", group)
            groups.append(group)
            print(src, j, flush=True)
    verify_groups([{"images": [], "photos": previous}, *groups])
    save(
        out / "seal.json",
        {p.name: digest(p.read_bytes()) for p in sorted(keys.glob("*.json"))},
    )


def cohort(root, seal):
    if seal.read_bytes() != (root / "seal.json").read_bytes():
        raise ValueError("Holdout seal changed")
    index = json.loads(seal.read_text())
    keys = root / "private"
    for src in SPLITS:
        for j in range(0, PER_SOURCE, 10):
            name = f"{src}-{j}.json"
            blob = (keys / name).read_bytes()
            if digest(blob) != index[name]:
                raise ValueError("Private manifest changed")
            g = json.loads(blob)
            if tuple(e["case"] for e in g["images"]) != CASES:
                raise ValueError("Missing or reordered workload")
            for e in g["images"]:
                yield (
                    f"{src}-{j}",
                    root / "inputs" / src / e["name"],
                    keys,
                    g["photos"],
                    e,
                )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("archives", "pilot", "out"):
        parser.add_argument(key, type=Path)
    parser.add_argument("roots", nargs=6, type=Path)
    build(**vars(parser.parse_args()))
