"""Select fresh photographs with distinct observed EXIF camera-model tags."""

import argparse
import hashlib
import io
import json
import random
import tarfile
from pathlib import Path

from PIL import Image

from baseline.carve import scan_offset
from benchmark.photos import digest, fingerprint
from benchmark.pilot import save
from benchmark.robust import SOURCES
from benchmark.volume import BLOCK, format_volume
from phase4.fixtures import scattered, verify_groups
from phase6.catalog import make_index
from recover import validate_jpeg

from .fixtures import PRIOR, items, verified

SEED = 71073


def model(data):
    try:
        with Image.open(io.BytesIO(data)) as im:
            value = im.getexif().get(272, "")
        if not isinstance(value, str):
            return ""
        return " ".join(value.lower().replace("\x00", "").split())
    except (ValueError, OSError, SyntaxError):
        return ""


def select(archives, pilot, b35, previous):
    # Resolve metadata by content hash only. No assumptions about untagged photos.
    historical = {r["sha256"] for r in previous}
    observed = {}
    candidates = {}
    for folder in (pilot, b35):
        for path in (folder / "private").glob("*.jpg"):
            if path.stem in historical:
                observed[path.stem] = model(verified(path, path.stem))
    for source in ("pets.tgz", "imagenette.tgz"):
        file = archives / source
        with file.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != SOURCES[source]:
                raise ValueError("Unexpected archive")
        with tarfile.open(file, "r|gz") as archive:
            for entry in archive:
                if not (
                    entry.isfile()
                    and entry.name.lower().endswith((".jpeg", ".jpg"))
                    and "/." not in entry.name
                    and 16384 <= entry.size <= 512000
                ):
                    continue
                data = archive.extractfile(entry).read()
                key = digest(data)
                tag = model(data)
                if key in historical:
                    observed[key] = tag
                elif tag:
                    candidates[key] = (data, tag)
    if set(observed) != historical or len(historical) != 3000:
        raise ValueError("Historical photos incomplete")
    models = set(observed.values())
    seen = list(previous)
    picked = []
    for key in sorted(candidates, key=lambda k: digest(f"{SEED}/{k}".encode())):
        data, tag = candidates[key]
        if tag in models:
            continue
        try:
            validate_jpeg(data)
            with Image.open(io.BytesIO(data)) as im:
                pixels = digest(im.convert("RGB").tobytes())
        except (OSError, ValueError, SyntaxError):
            continue
        dh = fingerprint(data)
        if any(
            pixels == p["pixel_hash"] or (dh ^ p["dhash"]).bit_count() <= 5
            for p in seen
        ):
            continue
        p = {
            "sha256": key,
            "pixel_hash": pixels,
            "dhash": dh,
            "model": tag,
            "length": len(data),
        }
        seen.append(p)
        models.add(tag)
        picked.append((p, data))
        if len(picked) == 40:
            break
    return picked, sum(bool(m) for m in observed.values())


def build(archives, pilot, b35, prior, wave, seal, out):
    history = json.loads(verified(prior, PRIOR))
    previous = {name: photos for name, _, _, photos, _ in items(wave, seal)}
    history.extend(p for photos in previous.values() for p in photos)
    picked, tagged = select(archives, pilot, b35, history)
    if not picked:
        raise ValueError("No eligible tagged photos")
    out.mkdir(parents=True, mode=0o700, exist_ok=False)
    keys = out / "private"
    keys.mkdir()
    blank = keys / "blank.img"
    format_volume(blank)
    groups = {}
    for i in range(0, len(picked), 8):
        batch = picked[i : i + 8]
        group = f"camera-{i}"
        photos = [p for p, _ in batch]
        for p, data in batch:
            (keys / (p["sha256"] + ".jpg")).write_bytes(data)
        catalog = make_index([keys / (p["sha256"] + ".jpg") for p in photos])
        (keys / (group + ".json")).write_bytes(catalog)
        folder = out / "inputs" / group
        folder.mkdir(parents=True)
        seed = f"{SEED}/{group}"
        clean = scattered(blank, folder, keys, photos, seed, variable=True)
        raw = bytearray((folder / clean["name"]).read_bytes())
        rng = random.Random(seed + "/single")
        targets = []
        for (_, data), t in zip(batch, clean["targets"], strict=True):
            pos = rng.randrange(max(BLOCK, scan_offset(data)), len(data) - 2)
            n, j = divmod(pos, BLOCK)
            raw[t["clusters"][n] * BLOCK + j] ^= 1 << rng.randrange(8)
            targets.append(dict(t, damaged=[n]))
        name = digest((seed + "/single").encode())[:20] + ".img"
        (folder / name).write_bytes(raw)
        single = {
            "name": name,
            "image_sha256": digest(raw),
            "case": "single",
            "targets": targets,
        }
        groups[group] = {
            "images": [clean, single],
            "photos": photos,
            "catalog": digest(catalog),
        }
    verify_groups([{"photos": history, "images": []}, *groups.values()])
    save(keys / "groups.json", groups)
    save(
        out / "seal.json",
        {
            "manifest": digest((keys / "groups.json").read_bytes()),
            "photos": len(picked),
            "historical_tagged": tagged,
        },
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("archives", "pilot", "b35", "prior", "wave", "seal", "out"):
        p.add_argument(key, type=Path)
    build(**vars(p.parse_args()))
