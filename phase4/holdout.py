"""Construct and seal a new photo cohort for the prefix experiment."""

import argparse
import json
from pathlib import Path

from benchmark.followup import FOLLOWUP, SPLITS, exclusions
from benchmark.photos import digest
from benchmark.pilot import save
from benchmark.robust import make_group, select
from benchmark.volume import format_volume

from .fixtures import pilot_groups, scattered, verify_groups

SEED = 414715
PER_SOURCE = 120


def build(sources, pilot, previous, exclude, out):
    if len(exclude) != 5:
        raise ValueError("Require the four follow-ups and the first Phase 4 evaluation")
    prior = exclusions(previous)
    for root in exclude:
        prior.extend(exclusions(root, SPLITS))
    prior.extend(p for g in pilot_groups(pilot) for p in g["photos"])
    if len(prior) != 775:
        raise ValueError("Incomplete development exclusions")
    verify_groups([{"images": [], "photos": prior}])
    out.mkdir(parents=True, exist_ok=False)
    keys = out / "private"
    keys.mkdir(mode=0o700)
    blank = keys / "blank.img"
    format_volume(blank)
    previous_photos = prior.copy()
    groups = []
    for src in SPLITS:
        archive = src + ".tgz"
        photos = []
        for _ in range(PER_SOURCE // 40):
            photos.extend(select(sources / archive, keys, prior, seed=SEED))
        folder = out / "inputs" / src
        folder.mkdir(parents=True)
        for i in range(0, PER_SOURCE, 10):
            batch = photos[i : i + 10]
            g = make_group(
                blank, keys, folder, batch, i, archive, seed_id=SEED, cases=FOLLOWUP
            )
            for variable in (False, True):
                seed = f"{SEED}/{src}/{i}" + ("/variable" if variable else "")
                g["images"].append(
                    scattered(blank, folder, keys, batch, seed, variable=variable)
                )
            save(keys / f"{src}-{i}.json", g)
            groups.append(g)
            print(src, i, flush=True)
    verify_groups([{"images": [], "photos": previous_photos}, *groups])
    save(
        out / "seal.json",
        {p.name: digest(p.read_bytes()) for p in sorted(keys.glob("*.json"))},
    )


def cohort(root, seal):
    if (root / "seal.json").read_bytes() != seal.read_bytes():
        raise ValueError("Holdout seal changed")
    sealed = json.loads(seal.read_text())
    keys = root / "private"
    for src in SPLITS:
        for i in range(0, PER_SOURCE, 10):
            name = f"{src}-{i}.json"
            blob = (keys / name).read_bytes()
            if digest(blob) != sealed[name]:
                raise ValueError("Private manifest changed")
            g = json.loads(blob)
            if [e["case"] for e in g["images"]] != [*FOLLOWUP, "scatter", "variable"]:
                raise ValueError("Missing or unexpected workload")
            for e in g["images"]:
                yield (
                    f"{src}-{i}",
                    root / "inputs" / src / e["name"],
                    keys,
                    g["photos"],
                    e,
                )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("sources", "pilot", "previous", "out"):
        p.add_argument(name, type=Path)
    p.add_argument("--exclude", nargs=5, type=Path, required=True)
    build(**vars(p.parse_args()))
