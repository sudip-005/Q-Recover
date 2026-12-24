"""Reproducible Phase 3.5 volumes. Originals and answer keys stay private."""

import argparse
import hashlib
import io
import itertools
import random
import tarfile
import zipfile
from contextlib import ExitStack
from pathlib import Path

from PIL import Image

from recover import validate_jpeg

from .churn import workload
from .layouts import layout, transfer, verify_map
from .photos import digest, fingerprint
from .pilot import save
from .volume import BLOCK, allocated, bitmap, format_volume

SOURCES = {
    "pets.tgz": "67195c5e1c01f1ab5f9b6a5d22b8c27a580d896ece458917e61d459337fa318d",
    "imagenette.tgz": "569b4497c98db6dd29f335d1f109cf315fe127053cedf69010d047f0188e158c",
    "caltech.zip": "331234750fc7f77520e50d9565e8b6907b03565e30320da1401130db08c61f91",
}
CASES = ("clean", "single_gap", "mixed_gaps", "shuffled", "sector", "cluster", "churn")
SEED = 350701
BATCH = 10


def select(path, keys, prior, *, seed=SEED):
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != SOURCES[path.name]:
            raise ValueError("Unexpected source archive")
    candidates = []
    with ExitStack() as stack:
        if path.suffix == ".zip":
            z = stack.enter_context(zipfile.ZipFile(path))
            file = stack.enter_context(
                z.open("caltech-101/101_ObjectCategories.tar.gz")
            )
        else:
            file = stack.enter_context(path.open("rb"))
        tar = stack.enter_context(tarfile.open(fileobj=file, mode="r|gz"))
        for item in tar:
            if (
                item.isfile()
                and 16384 <= item.size <= 120000
                and "/." not in item.name
                and item.name.lower().endswith((".jpg", ".jpeg"))
            ):
                candidates.append((item.name, tar.extractfile(item).read()))
    result = []
    categories = set()
    for name, data in sorted(
        candidates, key=lambda x: digest(f"{seed}/{x[0]}".encode())
    ):
        category = Path(name).parent.name
        if path.suffix == ".zip" and category in categories:
            continue
        try:
            validate_jpeg(data)
        except (ValueError, OSError, SyntaxError):
            continue
        with Image.open(io.BytesIO(data)) as photo:
            pixel = digest(photo.convert("RGB").tobytes())
        h = fingerprint(data)
        if any(
            pixel == p["pixel_hash"] or (h ^ p["dhash"]).bit_count() <= 5 for p in prior
        ):
            continue
        key = digest(data)
        (keys / (key + ".jpg")).write_bytes(data)
        p = {
            "name": name,
            "sha256": key,
            "length": len(data),
            "pixel_hash": pixel,
            "dhash": h,
        }
        prior.append(p)
        result.append(p)
        categories.add(category)
        if len(result) == (60 if path.suffix == ".zip" else 40):
            return result
    raise ValueError("Insufficient distinct baseline JPEGs")


def controlled(template, target, case, photos, seed):
    bits = bitmap(template)
    raw = bytearray(template.read_bytes())
    lengths = list(map(len, photos))
    rows = layout(
        "shuffled" if case in ("shuffled", "mixed_shuffle") else "four",
        lengths,
        bits,
        seed,
    )
    verify_map(rows, lengths, bits)
    transfer(raw, case, rows, photos, write=True)
    rng = random.Random(f"{seed}/{case}")
    occupied = {n for row in rows for n in row}
    if case == "mixed_shuffle":
        # With interleaving, a logical gap may contain other photos.
        # Fill only unoccupied free clusters inside the physical span.
        for c in range(min(occupied), max(occupied)):
            if c not in occupied and not allocated(bits, c):
                raw[c * BLOCK : (c + 1) * BLOCK] = (
                    rng.randbytes(BLOCK)
                    if rng.randrange(2)
                    else (b"timestamp log entry\n" * 256)[:BLOCK]
                )
    for row in rows:
        if case in ("single_gap", "mixed_gaps"):
            for left, right in itertools.pairwise(row):
                if right == left + 1:
                    continue
                for c in range(left + 1, right):
                    if allocated(bits, c):
                        continue
                    if c in occupied:
                        raise ValueError("Overlapping data")
                    if case == "mixed_gaps" and rng.randrange(2):
                        data = (b"log entry: transaction recorded\n" * 200)[:BLOCK]
                    else:
                        data = rng.randbytes(BLOCK)
                    raw[c * BLOCK : (c + 1) * BLOCK] = data
                    if case == "single_gap":
                        break
                if case == "single_gap":
                    break
        elif case in ("sector", "cluster"):
            pos = row[len(row) // 2] * BLOCK
            if case == "sector":
                pos += rng.randrange(8) * 512
            size = 512 if case == "sector" else BLOCK
            raw[pos : pos + size] = rng.randbytes(size)
    if case not in ("sector", "cluster"):
        transfer(raw, case, rows, photos)
    with target.open("xb") as f:
        f.write(raw)
    return rows


def make_group(
    template,
    keys,
    folder,
    photos,
    index,
    source,
    *,
    seed_id=SEED,
    cases=CASES,
    tight=False,
):
    paths = [keys / (p["sha256"] + ".jpg") for p in photos]
    data = [p.read_bytes() for p in paths]
    entries = []
    seed = f"{seed_id}/{source}/{index}"
    for case in cases:
        target = folder / (digest(f"{seed}/{case}".encode())[:20] + ".img")
        if case == "churn":
            format_volume(target)
            maps = workload(target, paths, seed, tight=tight)
        else:
            maps = controlled(template, target, case, data, seed)
        raw = target.read_bytes()
        bits = bitmap(target)
        targets = []
        for original, row in zip(data, maps, strict=True):
            changed = []
            for i, c in enumerate(row):
                ref = original[i * BLOCK : (i + 1) * BLOCK]
                if allocated(bits, c) or raw[c * BLOCK : c * BLOCK + len(ref)] != ref:
                    changed.append(i)
            if case != "churn" and len(changed) != int(case in ("sector", "cluster")):
                raise ValueError("Unexpected damage")
            targets.append({"clusters": row, "damaged": changed})
        entries.append(
            {
                "case": case,
                "name": target.name,
                "image_sha256": digest(raw),
                "targets": targets,
            }
        )
    return {"source": source, "photos": photos, "images": entries}


def build(sources, root):
    root.mkdir(parents=True, exist_ok=False)
    keys = root / "private"
    keys.mkdir(mode=0o700)
    template = keys / "blank.img"
    format_volume(template)
    prior = []
    for source in SOURCES:
        photos = select(sources / source, keys, prior)
        for i in range(0, len(photos), BATCH):
            split = Path(source).stem
            if split == "caltech" and i >= 40:
                split = "reserve"
            folder = root / "inputs" / split
            folder.mkdir(exist_ok=True, parents=True)
            print(split, i, flush=True)
            g = make_group(template, keys, folder, photos[i : i + BATCH], i, source)
            save(keys / f"{split}-{i}.json", g)
    # Commit to the exact private manifests without publishing labels.
    save(
        root / "seal.json",
        {p.name: digest(p.read_bytes()) for p in sorted(keys.glob("*.json"))},
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    build(args.archives, args.output)
