"""Build additional uneven, shuffled volumes using only the first three training groups."""

import argparse
import json
import shutil
from pathlib import Path

from .photos import digest
from .pilot import generate, save


def build_stress(pilot, output):
    source = pilot / "private"
    config = json.loads((source / "manifest.json").read_text())
    train = [group for group in config["groups"] if group["split"] == "train"]
    if len(train) < 3:
        raise ValueError("Need at least three training groups")
    output.mkdir(parents=True, exist_ok=False)
    keys = output / "private"
    keys.mkdir(mode=0o700)
    inputs = output / "inputs" / "train"
    inputs.mkdir(parents=True)
    template = source / "empty.img"
    if digest(template.read_bytes()) != config["template_sha256"]:
        raise ValueError("Template mismatch")
    shutil.copyfile(source / "LICENSE.txt", keys / "LICENSE.txt")
    groups = []
    for i, group in enumerate(train[:3]):
        paths = []
        for photo in group["photos"]:
            path = keys / (photo["sha256"] + ".jpg")
            shutil.copyfile(source / path.name, path)
            if digest(path.read_bytes()) != photo["sha256"]:
                raise ValueError("Original mismatch")
            paths.append(path)
        name = f"{i:03}.img"
        seed = 2026 + i
        entry = generate(template, inputs / name, "shuffled", paths, seed)
        entry.update(name=name, seed=seed)
        groups.append({"split": "train", "photos": group["photos"], "images": [entry]})
    save(keys / "manifest.json", {"groups": groups})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pilot", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    build_stress(args.pilot, args.output)
