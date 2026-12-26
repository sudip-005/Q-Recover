"""Seal the first Phase 7 wave before running any reader."""

import argparse
import io
import json
import random
from pathlib import Path

from PIL import Image

from benchmark.photos import digest
from benchmark.pilot import check_partitions, save
from benchmark.robust import CASES, select
from benchmark.volume import BLOCK, SIZE, allocated, bitmap, format_volume
from phase4.data import PROJECT
from phase4.fixtures import scattered, verify_groups
from phase6.fixtures61 import change

RESULTS = PROJECT / "results/phase7"
SEED = 712026
PILOT = "95d6379fb231222e8e9606dc617b69c47945113b0299325b7b819396d5812b65"
PRIOR = "f78fb49e993753a02a9cf2063408bc4a05b9471a2d9188b95564dd5905fa0b30"


def verified(path, expected):
    data = path.read_bytes()
    if digest(data) != expected:
        raise ValueError(f"Changed input {path.name}")
    return data


def paired(blank, folder, keys, photos, seed):
    """Two physically separate versions, no indication to the reader which changed."""
    rng = random.Random(seed + "/copies")
    bits = bitmap(blank)
    work = []
    for p in photos[:5]:
        data = (keys / (p["sha256"] + ".jpg")).read_bytes()
        bad = bytearray(data)
        offset = rng.randrange(BLOCK, len(data) - 2)
        bad[offset] ^= 1 << rng.randrange(8)
        work.extend([(p, data, []), (p, bad, [offset // BLOCK])])
    rng.shuffle(work)
    raw = bytearray(blank.read_bytes())
    targets = []
    cursor = 1
    for p, data, lost in work:
        count = (len(data) + BLOCK - 1) // BLOCK
        while cursor + count < SIZE // BLOCK and any(
            allocated(bits, c) for c in range(cursor - 1, cursor + count + 1)
        ):
            cursor += 1
        if cursor + count >= SIZE // BLOCK:
            raise ValueError("Volume full")
        raw[cursor * BLOCK : cursor * BLOCK + len(data)] = data
        targets.append(
            {
                "clusters": list(range(cursor, cursor + count)),
                "damaged": lost,
                "ref": p["sha256"],
            }
        )
        cursor += count + 2
    name = digest((seed + "/copies").encode())[:20] + ".img"
    (folder / name).write_bytes(raw)
    return {
        "name": name,
        "case": "copies",
        "targets": targets,
        "image_sha256": digest(raw),
    }


def encode(batch, keys, alternate):
    result = []
    for p in batch:
        stream = io.BytesIO()
        with Image.open(keys / (p["sha256"] + ".jpg")) as im:
            im.convert("RGB").save(
                stream,
                "JPEG",
                quality=94 if alternate else 86,
                subsampling=0 if alternate else 2,
                optimize=True,
                restart_marker_rows=0 if alternate else 4,
            )
        data = stream.getvalue()
        if len(data) <= BLOCK:
            raise ValueError("Too small to fragment")
        key = digest(data)
        (keys / (key + ".jpg")).write_bytes(data)
        result.append({"sha256": key, "length": len(data)})
    return result


def build(pilot, b35, archives, prior, out):
    out.mkdir(parents=True, mode=0o700, exist_ok=False)
    keys = out / "private"
    keys.mkdir(mode=0o700)
    seen = json.loads(verified(prior, PRIOR))
    manifest = json.loads(verified(pilot / "private/manifest.json", PILOT))
    check_partitions(manifest["groups"])
    locked = json.loads((RESULTS.parent / "phase35/seal.json").read_bytes())
    original = [
        ("flowers-" + str(i), pilot, "test", g)
        for i, g in enumerate(manifest["groups"])
        if g["split"] == "test"
    ]
    for i in (40, 50):
        name = f"reserve-{i}.json"
        g = json.loads(verified(b35 / "private" / name, locked[name]))
        if len(g["photos"]) != 10 or tuple(e["case"] for e in g["images"]) != CASES:
            raise ValueError("Incomplete reserve")
        original.append((f"caltech-{i}", b35, "reserve", g))
    groups = {}
    for group, root, split, g in original:
        folder = out / "inputs" / group
        folder.mkdir(parents=True)
        for p in g["photos"]:
            name = p["sha256"] + ".jpg"
            (keys / name).write_bytes(verified(root / "private" / name, p["sha256"]))
        for e in g["images"]:
            if split == "test":
                e["targets"] = [
                    {"clusters": r, "damaged": d}
                    for r, d in zip(e["clusters"], e["missing"], strict=True)
                ]
            image = root / "inputs" / split / e["name"]
            verified(image, e["image_sha256"])
            (folder / image.name).symlink_to(image.resolve())
        groups[group] = g
    history = {"photos": list(seen), "images": []}
    verify_groups([history, *groups.values()])
    seen.extend(p for g in groups.values() for p in g["photos"])
    blank = keys / "blank.img"
    format_volume(blank)
    for source in ("imagenette", "pets"):
        for i in (0, 40):
            pool = select(archives / (source + ".tgz"), keys, seen, seed=SEED)
            for j in range(0, 40, 10):
                batch = pool[j : j + 10]
                group = f"{source}-{i + j}"
                seed = f"{SEED}/{group}"
                folder = out / "inputs" / group
                folder.mkdir(parents=True)
                clean = scattered(blank, folder, keys, batch, seed, variable=True)
                damaged = change(clean, folder, keys, batch, seed, "single")
                alternate = j % 20 == 0
                recoded = encode(batch, keys, alternate)
                stress = scattered(
                    blank, folder, keys, recoded, seed + "/codec", variable=True
                )
                stress["case"] = "444" if alternate else "restart"
                for p, t in zip(recoded, stress["targets"], strict=True):
                    t["ref"] = p["sha256"]
                groups[group] = {
                    "photos": batch,
                    "images": [
                        clean,
                        damaged,
                        stress,
                        paired(blank, folder, keys, batch, seed),
                    ],
                }
    verify_groups([history, *groups.values()])
    if len(seen) != 3000:
        raise ValueError("Incomplete cohort")
    save(keys / "wave.json", groups)
    save(
        out / "seal.json",
        {
            "wave": digest((keys / "wave.json").read_bytes()),
            "groups": len(groups),
            "images": {
                e["name"]: e["image_sha256"]
                for g in groups.values()
                for e in g["images"]
            },
        },
    )


def items(root, seal=RESULTS / "seal.json"):
    index = json.loads(seal.read_bytes())
    keys = root / "private"
    groups = json.loads(verified(keys / "wave.json", index["wave"]))
    names = {e["name"]: e["image_sha256"] for g in groups.values() for e in g["images"]}
    if len(groups) != 21 or len(names) != 99 or names != index["images"]:
        raise ValueError("Incomplete evaluation")
    for group, g in groups.items():
        for e in g["images"]:
            image = root / "inputs" / group / e["name"]
            yield group, image, keys, g["photos"], e


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("pilot", "b35", "archives", "prior", "out"):
        p.add_argument(name, type=Path)
    build(**vars(p.parse_args()))
