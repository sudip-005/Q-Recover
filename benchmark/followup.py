"""New photos from two known sources for a frozen Phase 3.5 follow-up."""

import argparse
import json
from pathlib import Path

from .photos import digest
from .pilot import save
from .robust import BATCH, CASES, make_group, select
from .volume import format_volume

SEED = 351902
SPLITS = ("pets", "imagenette")
FOLLOWUP = (*CASES, "mixed_shuffle")


def exclusions(previous, sources=(*SPLITS, "caltech")):
    """Read fingerprints only from previously evaluated groups."""
    seal = json.loads((previous / "seal.json").read_text())
    prior = []
    for source in sources:
        for i in range(0, 40, BATCH):
            name = f"{source}-{i}.json"
            blob = (previous / "private" / name).read_bytes()
            if digest(blob) != seal[name]:
                raise ValueError("Previous manifest changed")
            prior.extend(json.loads(blob)["photos"])
    if len({p["sha256"] for p in prior}) != 40 * len(sources):
        raise ValueError("Incomplete previous cohort")
    return prior


def build(sources, previous, root, followup=None, confirmation=None):
    prior = exclusions(previous)
    seed = SEED
    if followup is not None:
        prior.extend(exclusions(followup, SPLITS))
        seed = 351903
    if confirmation is not None:
        if followup is None:
            raise ValueError("Both previous evaluation directories are required")
        prior.extend(exclusions(confirmation, SPLITS))
        seed = 351904
    if len({p["sha256"] for p in prior}) != len(prior):
        raise ValueError("Duplicate exclusion cohort")
    root.mkdir(parents=True, exist_ok=False)
    keys = root / "private"
    keys.mkdir(mode=0o700)
    template = keys / "blank.img"
    format_volume(template)
    for split in SPLITS:
        source = split + ".tgz"
        photos = select(sources / source, keys, prior, seed=seed)
        folder = root / "inputs" / split
        folder.mkdir(parents=True)
        for i in range(0, len(photos), BATCH):
            group = make_group(
                template,
                keys,
                folder,
                photos[i : i + BATCH],
                i,
                source,
                seed_id=seed,
                cases=FOLLOWUP,
                tight=confirmation is None,
            )
            save(keys / f"{split}-{i}.json", group)
    save(
        root / "seal.json",
        {p.name: digest(p.read_bytes()) for p in sorted(keys.glob("*.json"))},
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", type=Path)
    parser.add_argument("previous", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--exclude-followup",
        type=Path,
        help="Exclude the first follow-up cohort and build the final check",
    )
    parser.add_argument(
        "--exclude-confirmation",
        type=Path,
        help="Also exclude the second follow-up cohort for a new conflict check",
    )
    args = parser.parse_args()
    build(
        args.archives,
        args.previous,
        args.output,
        args.exclude_followup,
        args.exclude_confirmation,
    )
