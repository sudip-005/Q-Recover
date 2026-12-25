"""Repeat only the stress layout on copies with each injected bit restored."""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from benchmark.photos import digest
from benchmark.pilot import save
from benchmark.volume import BLOCK

from .collect import RESULTS, one
from .fixtures import cohort
from .model import estimate, matrix
from .runtime import load_model
from .train import read


def restore(item, folder):
    group, image, keys, photos, entry = item
    raw = bytearray(image.read_bytes())
    if digest(raw) != entry["image_sha256"]:
        raise ValueError("Changed source")
    altered = set()
    targets = []
    for photo, t in zip(photos, entry["targets"], strict=True):
        targets.append(dict(t, damaged=[]))
        if not t["damaged"]:
            continue
        (k,) = t["damaged"]
        ref = (keys / (photo["sha256"] + ".jpg")).read_bytes()
        if digest(ref) != photo["sha256"]:
            raise ValueError("Changed reference")
        pos = t["clusters"][k] * BLOCK
        block = ref[k * BLOCK : (k + 1) * BLOCK]
        old = raw[pos : pos + len(block)]
        if sum((a ^ b).bit_count() for a, b in zip(block, old, strict=True)) != 1:
            raise ValueError("Expected exactly one changed bit")
        raw[pos : pos + len(block)] = block
        altered.add(t["clusters"][0] * BLOCK)
    if len(altered) != 6:
        raise ValueError("Unexpected damage count")
    dest = folder / image.name
    with dest.open("xb") as f:
        f.write(raw)
    control = dict(entry, targets=targets, image_sha256=digest(raw))
    return (group, dest, keys, photos, control), altered


def paired(root, test, out, jobs=4, *, seal=RESULTS / "seal.json", study=None):
    model = study or load_model()
    if model["seal"] != digest(seal.read_bytes()):
        raise ValueError("Different study")
    cases = {
        r["group"]: r for r in read(test, "test", seal) if r["case"] == "bit_error"
    }
    out.mkdir(parents=True, mode=0o700, exist_ok=False)
    copies = []
    victims = {}
    with TemporaryDirectory(dir=out) as tmp:
        for item in cohort(root, seal, "test"):
            if item[-1]["case"] == "bit_error":
                if cases[item[0]]["image"] != item[-1]["image_sha256"]:
                    raise ValueError("Unpaired stress volume")
                control, victims[item[0]] = restore(item, Path(tmp))
                copies.append(control)
        with ProcessPoolExecutor(jobs) as pool:
            names = list(pool.map(one, [(item, out) for item in copies]))
    matched = []
    clean_exact = wrong = changed_wrong = 0
    for name in names:
        row = json.loads((out / (name + ".json")).read_text())
        group = row["group"]
        clean = {e["header"]: e for e in row["candidates"] if e["exact"]}
        corrupt = {e["header"]: e for e in cases[group]["candidates"] if not e["exact"]}
        affected = victims[group]
        clean_exact += len(affected & clean.keys())
        wrong += len(corrupt)
        changed_wrong += len(affected & corrupt.keys())
        for h in sorted(affected & clean.keys() & corrupt.keys()):
            a, b = clean[h]["features"], corrupt[h]["features"]
            p, q = estimate(model, matrix([a, b]))
            matched.append((a == b, float(p - q)))
    save(
        out / "paired.json",
        {
            "groups": len(cases),
            "injected": sum(map(len, victims.values())),
            "exact_after_restoration_among_injected": clean_exact,
            "wrong_before_restoration": wrong,
            "wrong_among_injected": changed_wrong,
            "paired_wrong_to_exact": len(matched),
            "identical_features": sum(same for same, _ in matched),
            "identical_probability": sum(d == 0 for _, d in matched),
            "clean_probability_higher": sum(d > 0 for _, d in matched),
        },
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("root", "test", "out"):
        p.add_argument(k, type=Path)
    p.add_argument("--jobs", type=int, default=4)
    paired(**vars(p.parse_args()))
