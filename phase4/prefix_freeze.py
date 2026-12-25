"""Record all training and evaluation inputs before testing the new cohort."""

import argparse
import json
from importlib.metadata import version
from pathlib import Path
from platform import python_version

from benchmark.photos import digest
from benchmark.pilot import save

from .context import LIMIT, MESSAGE, PREFIXES
from .evaluate import summary
from .prefix_eval import REFERENCE, TIMEOUT
from .prefix_score import FEATURES, SEEDS
from .reader import STOP, WIDTH


def lock(graphs, validation, folder):
    def hashes(d):
        return {p.name: digest(p.read_bytes()) for p in sorted(d.iterdir())}

    records = json.loads((validation / "records.json").read_text())
    rows = {m: summary(r) for m, r in records.items()}
    if (
        rows["prefix"]["false_complete_rate"] is None
        or rows["prefix"]["false_complete_rate"] > 0.01
    ):
        raise ValueError("Validation error limit exceeded")
    save(folder / "validation.json", rows)
    lock = {
        "base": "d9a9ae9c5c895e9983628d061cb619cc01c017a5",
        "models": hashes(folder / "models"),
        "reference": hashes(REFERENCE),
        "indexes": {
            k: digest((graphs / k / "index.json").read_bytes())
            for k in ("train", "validation")
        },
        "seal": digest((folder / "seal.json").read_bytes()),
        "seeds": SEEDS,
        "link_features": FEATURES,
        "message_features": MESSAGE,
        "prefix_width": PREFIXES,
        "probe_limit": LIMIT,
        "search_width": WIDTH,
        "stop": STOP,
        "timeout_seconds": TIMEOUT,
        "python": python_version(),
        "dependencies": {
            k: version(k)
            for k in ("numpy", "torch", "torch-geometric", "dissect.ntfs", "Pillow")
        },
    }
    save(folder / "lock.json", lock)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("graphs", "validation", "folder"):
        p.add_argument(k, type=Path)
    lock(**vars(p.parse_args()))
