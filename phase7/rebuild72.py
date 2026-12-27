"""Regenerate the new trial with private exclusions and pinned public archives.

NTFS format metadata can vary. Require exactly the same ordered photo IDs,
digests, physical placements and damaged clusters. Recheck the changed bits
against a format-independent fingerprint of the trial clusters.
"""

import argparse
import hashlib
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from benchmark.volume import BLOCK, bitmap
from phase6.consensus import acquire

from .fixtures import verified
from .score import check_damage, truth_for
from .transfer import SEED, perturb, prepare

EXCLUSIONS = "15e93fb24ee64c97273b6412ecec424bf61b7d32b7bd260a2e4df3c240818c95"


def fingerprint(root):
    keys = root / "private"
    seal = json.loads((root / "seal.json").read_bytes())
    groups = json.loads(verified(keys / "groups.json", seal["manifest"]))
    result = hashlib.sha256()
    for name, g in sorted(groups.items()):
        photos = g["photos"]
        for p in photos:
            result.update(bytes.fromhex(p["sha256"]))
        entries = g["images"]
        clean = entries[0]
        folder = root / "inputs" / name
        raw = verified(folder / clean["name"], clean["image_sha256"])
        for j, e in enumerate(entries):
            if j == 0:
                data = raw
            else:
                data, manifest = perturb(
                    raw, clean, photos, keys, f"{SEED}/{name}/read{j - 1}"
                )
                if manifest != e:
                    raise ValueError("Acquisition changed")
                if j == 1:
                    verified(folder / e["name"], e["image_sha256"])
            result.update(json.dumps(e["targets"], sort_keys=True).encode())
            for target in e["targets"]:
                for i in target["clusters"]:
                    result.update(data[i * BLOCK : (i + 1) * BLOCK])
    return result.hexdigest()


def rebuild(records, archives, flowers, out):
    previous = json.loads(verified(records / "exclusions.json", EXCLUSIONS))
    prepare(archives, flowers, previous, out)
    if (
        fingerprint(out)
        != json.loads((records / "placement.json").read_bytes())["digest"]
    ):
        raise ValueError("Reconstructed layout differs from the trial")


def persistent(root):
    """Negative control for the three-read combiner only.

    Repeat exactly the same damaged observation. No independent evidence exists.
    The ordinary single-read trial already scores the resulting bytes.
    """
    seal = json.loads((root / "seal.json").read_bytes())
    groups = json.loads(verified(root / "private/groups.json", seal["manifest"]))
    controls = []
    with TemporaryDirectory() as tmp:
        for name, g in groups.items():
            entry = g["images"][1]
            path = root / "inputs" / name / entry["name"]
            raw = verified(path, entry["image_sha256"])
            truth = truth_for(root / "private", g["photos"], entry)
            check_damage(raw, bitmap(path), truth, "single")
            paths = [path, Path(tmp) / "second", Path(tmp) / "third"]
            for copy in paths[1:]:
                shutil.copyfile(path, copy)
            source, log = acquire(paths)
            if source != raw or not log["identical"] or log["sectors"]:
                raise ValueError("Unanimous reads changed")
            affected = sum(bool(t["damaged"]) for t in entry["targets"])
            controls.append(
                {
                    "group": name,
                    "affected": affected,
                    "source": entry["image_sha256"],
                    "log": log,
                }
            )
    return controls


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("records", "archives", "flowers", "out"):
        p.add_argument(key, type=Path)
    rebuild(**vars(p.parse_args()))
