"""Replay the same bit differences on protected copies of known lab originals.

This post-trial diagnostic needs the private originals and does not repair
the previously observed unprotected bytes. It measures the JPEG step only.
"""

import argparse
import json
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from benchmark.pilot import save
from phase6.protect import PREFIX, SIZE, protect, restore

from .fixtures import verified


def replay(previous, runs, cases, out):
    key = Ed25519PrivateKey.generate()
    evidence = []
    for row in json.loads(cases.read_bytes()):
        if row["arm"] != "single-deep":
            continue
        folder = runs / row["group"] / row["arm"]
        obs = json.loads((folder / "observation.json").read_bytes())
        (item,) = [v for v in obs["report"]["outputs"] if v["header"] == row["header"]]
        ref = verified(previous / "private" / (row["ref"] + ".jpg"), row["ref"])
        candidate = verified(folder / "files" / item["name"], row["sha256"])
        ((pos, mask),) = [
            (i, a ^ b)
            for i, (a, b) in enumerate(zip(ref, candidate, strict=True))
            if a != b
        ]
        if mask.bit_count() != 1:
            raise ValueError("Expected one bit")
        # Only sign the clean reference. Use the unchanged embedded record
        # with precisely the historical candidate's bytes on both sides.
        protected = protect(ref, key)
        start = protected.index(PREFIX)
        altered = (
            candidate[:start] + protected[start : start + SIZE] + candidate[start:]
        )
        got, proof = restore(altered, key.public_key())
        evidence.append(
            {
                "ref": row["ref"],
                "observed": row["sha256"],
                "offset": pos,
                "mask": mask,
                "exact": got == ref,
                "proof": proof,
            }
        )
    save(out, evidence)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("previous", "runs", "cases", "out"):
        p.add_argument(k, type=Path)
    replay(**vars(p.parse_args()))
