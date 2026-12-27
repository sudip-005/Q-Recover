"""Prepare a disjoint photo transfer check without looking at reader output."""

import argparse
import hashlib
import io
import json
import random
import tarfile
from pathlib import Path

from PIL import Image

from baseline.carve import scan_offset
from benchmark.photos import ARCHIVE, digest, fingerprint
from benchmark.pilot import save
from benchmark.robust import SOURCES
from benchmark.volume import BLOCK, format_volume
from phase4.fixtures import scattered, verify_groups
from recover import validate_jpeg

from .fixtures import PRIOR, items, verified
from .recheck import camera_items

SEED = 720301
STRATA = (("flowers", 48, True), ("pets", 48, True), ("imagenette", 32, False))


def select(path, source, n, long_header, prior, keys):
    expected = ARCHIVE if source == "flowers" else SOURCES[path.name]
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != expected:
            raise ValueError("Unexpected photo archive")
    known = {p["sha256"] for p in prior}
    candidates = {}
    with tarfile.open(path, "r|gz") as archive:
        for entry in archive:
            if not (
                entry.isfile()
                and 16384 <= entry.size <= 512000
                and "/." not in entry.name
                and entry.name.lower().endswith((".jpg", ".jpeg"))
            ):
                continue
            data = archive.extractfile(entry).read()
            key = digest(data)
            rank = digest(f"{SEED}/{key}".encode())
            if key in known or (len(candidates) >= 512 and rank >= max(candidates)):
                continue
            scan = scan_offset(data)
            if not scan or (scan > BLOCK) != long_header:
                continue
            candidates[rank] = (key, data)
            if len(candidates) > 512:
                del candidates[max(candidates)]
    picked = []
    for rank in sorted(candidates):
        key, data = candidates[rank]
        try:
            validate_jpeg(data)
            with Image.open(io.BytesIO(data)) as im:
                pixel = digest(im.convert("RGB").tobytes())
        except (OSError, SyntaxError, ValueError):
            continue
        h = fingerprint(data)
        if any(
            pixel == p["pixel_hash"] or (h ^ p["dhash"]).bit_count() <= 5 for p in prior
        ):
            continue
        p = {"sha256": key, "pixel_hash": pixel, "dhash": h, "length": len(data)}
        prior.append(p)
        picked.append(p)
        (keys / (key + ".jpg")).write_bytes(data)
        if len(picked) == n:
            return picked
    raise ValueError("Insufficient eligible photos")


def perturb(raw, clean, photos, keys, seed):
    rng = random.Random(seed)
    copy = bytearray(raw)
    targets = []
    for p, t in zip(photos, clean["targets"], strict=True):
        data = verified(keys / (p["sha256"] + ".jpg"), p["sha256"])
        pos = rng.randrange(max(scan_offset(data), BLOCK), len(data) - 2)
        k, j = divmod(pos, BLOCK)
        copy[t["clusters"][k] * BLOCK + j] ^= 1 << rng.randrange(8)
        targets.append(dict(t, damaged=[k]))
    return copy, {
        "case": "single",
        "name": digest(seed.encode())[:20] + ".img",
        "targets": targets,
        "image_sha256": digest(copy),
    }


def prepare(archives, flowers, history, out):
    if len(history) != 3032:
        raise ValueError("Missing prior photos")
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    keys = out / "private"
    keys.mkdir()
    blank = keys / "template.img"
    format_volume(blank)
    groups = {}
    seen = list(history)
    for source, n, long_header in STRATA:
        path = flowers if source == "flowers" else archives / (source + ".tgz")
        pool = select(path, source, n, long_header, seen, keys)
        for i in range(0, n, 8):
            photos = pool[i : i + 8]
            group = f"{source}-{i}"
            folder = out / "inputs" / group
            folder.mkdir(parents=True)
            seed = f"{SEED}/{group}"
            clean = scattered(blank, folder, keys, photos, seed, variable=True)
            raw = verified(folder / clean["name"], clean["image_sha256"])
            images = [clean]
            for j in range(3):
                data, entry = perturb(raw, clean, photos, keys, f"{seed}/read{j}")
                if j == 0:
                    (folder / entry["name"]).write_bytes(data)
                images.append(entry)
            groups[group] = {"photos": photos, "images": images}
    verify_groups([{"photos": history, "images": []}, *groups.values()])
    save(keys / "groups.json", groups)
    save(
        out / "seal.json",
        {
            "manifest": digest((keys / "groups.json").read_bytes()),
            "excluded": len(history),
            "photos": len(seen) - len(history),
        },
    )


def build(archives, flowers, prior, wave, seal, cameras, out):
    history = json.loads(verified(prior, PRIOR))
    for batch in (items(wave, seal), camera_items(cameras)):
        for photos in {name: pp for name, _, _, pp, _ in batch}.values():
            history.extend(photos)
    prepare(archives, flowers, history, out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archives", "flowers", "prior", "wave", "seal", "cameras", "out"):
        parser.add_argument(name, type=Path)
    build(**vars(parser.parse_args()))
