"""Build and replay trusted local Phase 2 manifests."""

import json
import random
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from .blind import reader
from .layouts import CASES, layout, lost, transfer, verify_map
from .photos import ARCHIVE, digest, prepare
from .volume import BLOCK, SIZE, bitmap, format_volume, ordinary

SPLITS = ["train"] * 14 + ["validation"] * 3 + ["test"] * 3
BATCH = 15


def save(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def generate(template, target, case, paths, seed):
    photos = [path.read_bytes() for path in paths]
    lengths = list(map(len, photos))
    if case == "ordinary":
        shutil.copyfile(template, target)
        maps = ordinary(target, paths)
    else:
        maps = layout(case, lengths, bitmap(template), seed)
        data = bytearray(template.read_bytes())
        transfer(data, case, maps, photos, write=True)
        with target.open("xb") as out:
            out.write(data)
    verify_map(maps, lengths, bitmap(target))
    image = target.read_bytes()
    transfer(image, case, maps, photos)
    return {
        "case": case,
        "clusters": maps,
        "missing": [list(lost(case, row)) for row in maps],
        "image_sha256": digest(image),
    }


def build(root, archive, seed=42):
    root.mkdir(parents=True, exist_ok=False)
    keys = root / "private"
    keys.mkdir(mode=0o700)
    photos = prepare(archive, keys, seed)
    template = keys / "empty.img"
    format_volume(template)
    manifest = {
        "version": 1,
        "seed": seed,
        "archive_sha256": ARCHIVE,
        "cluster_size": BLOCK,
        "template_sha256": digest(template.read_bytes()),
        "groups": [],
    }
    rng = random.Random(seed)
    ids = iter(rng.sample(range(100000, 999999), len(SPLITS) * len(CASES)))
    for index, split in enumerate(SPLITS):
        folder = root / "inputs" / split
        folder.mkdir(parents=True, exist_ok=True)
        batch = photos[index * BATCH : (index + 1) * BATCH]
        paths = [keys / (p["sha256"] + ".jpg") for p in batch]
        group = {"split": split, "photos": batch, "images": []}
        for case in CASES:
            name = f"{next(ids)}.img"
            result = generate(
                template, folder / name, case, paths, f"{seed}/{index}/{case}"
            )
            group["images"].append(dict(name=name, **result))
        manifest["groups"].append(group)
    save(keys / "manifest.json", manifest)


def check_partitions(groups):
    seen = {
        key: set() for key in ("author", "sha256", "pixel_hash", "name", "image_sha256")
    }
    fingerprints = []
    if [g["split"] for g in groups] != SPLITS:
        raise ValueError("Invalid split assignments")
    for group in groups:
        if len(group["photos"]) != BATCH or [
            x["case"] for x in group["images"]
        ] != list(CASES):
            raise ValueError("Missing photo or case")
        for row in group["photos"] + group["images"]:
            fields = (
                ("author", "sha256", "pixel_hash")
                if "author" in row
                else ("name", "image_sha256")
            )
            for field in fields:
                if row[field] in seen[field]:
                    raise ValueError(f"Repeated {field} across pilot")
                seen[field].add(row[field])
        for photo in group["photos"]:
            h = photo["dhash"]
            if any((h ^ old).bit_count() <= 5 for old in fingerprints):
                raise ValueError("Near-duplicate photograph")
            fingerprints.append(h)


def replay(root):
    keys = root / "private"
    answer = keys / "manifest.json"
    manifest = json.loads(answer.read_text(encoding="utf-8"))
    template = keys / "empty.img"
    if (
        manifest["version"] != 1
        or manifest["archive_sha256"] != ARCHIVE
        or manifest["cluster_size"] != BLOCK
        or template.stat().st_size != SIZE
        or digest(template.read_bytes()) != manifest["template_sha256"]
    ):
        raise ValueError("Invalid template or manifest")
    groups = manifest["groups"]
    check_partitions(groups)
    report = {
        "photos": 0,
        "splits": {},
        "images": 0,
        "byte_exact_replays": 0,
        "ntfs_replays": 0,
        "complete_targets": 0,
        "incomplete_targets": 0,
        "denied_opens": 0,
        "original_bytes": 0,
    }
    for index, group in enumerate(groups):
        split = group["split"]
        paths = []
        for photo in group["photos"]:
            path = keys / (photo["sha256"] + ".jpg")
            if (
                path.stat().st_size != photo["length"]
                or digest(path.read_bytes()) != photo["sha256"]
            ):
                raise ValueError("Original changed")
            paths.append(path)
            report["original_bytes"] += photo["length"]
        report["photos"] += len(paths)
        report["splits"][split] = report["splits"].get(split, 0) + len(paths)
        for entry in group["images"]:
            case = entry["case"]
            image = root / "inputs" / split / entry["name"]
            raw = image.read_bytes()
            if digest(raw) != entry["image_sha256"]:
                raise ValueError("Source image changed")
            verify_map(
                entry["clusters"], [p.stat().st_size for p in paths], bitmap(image)
            )
            transfer(raw, case, entry["clusters"], [p.read_bytes() for p in paths])
            with TemporaryDirectory() as tmp:
                fresh = generate(
                    template,
                    Path(tmp) / "replay.img",
                    case,
                    paths,
                    f"{manifest['seed']}/{index}/{case}",
                )
                for field in ("case", "clusters", "missing"):
                    if fresh[field] != entry[field]:
                        raise ValueError("Replay does not match recorded block map")
                if case == "ordinary":
                    # ntfs-3g sets new filesystem timestamps when writing files.
                    report["ntfs_replays"] += 1
                elif fresh["image_sha256"] != entry["image_sha256"]:
                    raise ValueError("Controlled replay differs")
                else:
                    report["byte_exact_replays"] += 1
            forbidden = [answer, template, *paths]
            probe = reader(image, forbidden)
            if probe != {"headers": len(paths), "denied": len(forbidden)}:
                raise ValueError(f"Reader probe mismatch {probe}")
            report["denied_opens"] += probe["denied"]
            report["images"] += 1
            report[
                "incomplete_targets" if case == "missing" else "complete_targets"
            ] += len(paths)
    return report
