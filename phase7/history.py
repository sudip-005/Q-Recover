"""Reconstruct the 2,775 previous development and audit photos for exclusion."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from benchmark.pilot import save
from benchmark.robust import select
from phase4.fixtures import verify_groups
from phase6.fixtures61 import ARMS, SEED, SPLITS, exclusions


def build(archives, pilot, roots, out):
    out.mkdir(parents=True, mode=0o700, exist_ok=False)
    with TemporaryDirectory(dir=out) as tmp:
        keys = Path(tmp)
        prior = exclusions(archives, pilot, roots, keys)
        for n in ARMS.values():
            for src in SPLITS:
                for _ in range(n // 40):
                    select(archives / (src + ".tgz"), keys, prior, seed=SEED)
        if len(prior) != 2775:
            raise ValueError("Incomplete development exclusions")
        verify_groups([{"photos": prior, "images": []}])
        save(out / "prior.json", prior)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("archives", "pilot", "out"):
        p.add_argument(name, type=Path)
    p.add_argument("roots", nargs=6, type=Path)
    build(**vars(p.parse_args()))
