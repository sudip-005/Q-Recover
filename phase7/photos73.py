"""Reserve independent clean calibration and paired test photographs."""

import argparse
import json
from pathlib import Path

from benchmark.photos import digest
from benchmark.pilot import save
from benchmark.robust import select as categories
from phase4.fixtures import verify_groups

from .calibrate73 import CALIBRATION, TEST
from .fixtures import verified
from .rebuild72 import EXCLUSIONS
from .transfer import select

SEED = 731201
SOURCES = ("flowers", "pets", "imagenette")


def build(records, previous, archives, flowers, out):
    prior = json.loads(verified(records / "exclusions.json", EXCLUSIONS))
    # Replicas can have different boot timestamps. Verify the actual ordered
    # photo identities against the study exclusion list as well.
    manifest = (previous / "private/groups.json").read_bytes()
    groups = json.loads(manifest)
    prior.extend(p for g in groups.values() for p in g["photos"])
    if len(prior) != 3160:
        raise ValueError("Incomplete previous cohorts")
    out.mkdir(mode=0o700, exist_ok=False, parents=True)
    keys = out / "private"
    keys.mkdir()
    for arm in ("calibration", "test"):
        batches = {}
        for src in SOURCES:
            archive = flowers if src == "flowers" else archives / (src + ".tgz")
            if src == "imagenette":
                pool = select(archive, src, 120, False, prior, keys)
            else:
                short = select(archive, src, 60, False, prior, keys)
                long = select(archive, src, 60, True, prior, keys)
                pool = [p for pair in zip(short, long, strict=True) for p in pair]
            batches[src] = pool
        if arm == "test":
            batches["caltech"] = categories(
                archives / "caltech.zip", keys, prior, seed=SEED
            )
            batches["caltech"] = [
                {k: v for k, v in p.items() if k != "name"} for p in batches["caltech"]
            ]
        save(keys / (arm + ".json"), batches)
    verify_groups([{"photos": prior, "images": []}])
    seal = {
        name: digest((keys / (name + ".json")).read_bytes())
        for name in ("calibration", "test")
    }
    if seal != {"calibration": CALIBRATION, "test": TEST}:
        raise ValueError("Unexpected study identities or ordering")
    seal.update(excluded=3160, unique=len(prior), history=digest(manifest))
    save(out / "seal.json", seal)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("records", "previous", "archives", "flowers", "out"):
        parser.add_argument(name, type=Path)
    build(**vars(parser.parse_args()))
