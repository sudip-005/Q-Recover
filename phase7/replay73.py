"""Retrospective analysis of previously scored deep candidates, without reranking."""

import argparse
import io
import json
from pathlib import Path

import numpy as np
from PIL import Image

from benchmark.photos import digest
from benchmark.pilot import save
from phase6.forensics import examine
from phase6.screen import screen

from .fixtures import verified
from .score import truth_for


def rgb(blob):
    with Image.open(io.BytesIO(blob)) as im:
        return np.asarray(im.convert("RGB"), dtype=np.int16)


def replay(previous, runs, out):
    keys = previous / "private"
    seal = json.loads((previous / "seal.json").read_bytes())
    groups = json.loads(verified(keys / "groups.json", seal["manifest"]))
    cases = []
    for group, entry in groups.items():
        for i, arm in enumerate(("intact-deep", "single-deep")):
            truth = truth_for(keys, entry["photos"], entry["images"][i])
            folder = runs / group / arm
            obs = json.loads((folder / "observation.json").read_bytes())
            for row in obs["report"]["outputs"]:
                if row["status"] != "review":
                    continue
                ref = truth[row["header"]][0]
                data = verified(folder / "files" / row["name"], row["sha256"])
                if (
                    len(data) != len(ref)
                    or sum((x ^ y).bit_count() for x, y in zip(data, ref, strict=True))
                    != i
                ):
                    raise ValueError("Previous export is not the expected pair")
                delta = np.abs(rgb(data) - rgb(ref)).max(axis=2)
                check = examine(data, screen(data))
                cases.append(
                    {
                        "group": group,
                        "arm": arm,
                        "header": row["header"],
                        "ref": digest(ref),
                        "sha256": digest(data),
                        "pixels": int((delta > 0).sum()),
                        "max_change": int(delta.max()),
                        "old": row["warning"],
                        "alert": row["warning"] or check["alert"],
                        "detail": check,
                    }
                )
    save(out, cases)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("previous", "runs", "out"):
        p.add_argument(k, type=Path)
    replay(**vars(p.parse_args()))
