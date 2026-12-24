"""Scan each volume of one split in its own isolated reader process."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .compare import launch


def run(root, out, split, jobs):
    if split not in {"pets", "imagenette", "caltech"}:
        raise ValueError("Unavailable split")
    files = sorted((root / "inputs" / split).glob("*.img"))
    if not files:
        raise ValueError("No images")
    out.mkdir(exist_ok=False, parents=True)

    def extract(image):
        dest = out / image.stem
        dest.mkdir()
        return launch(
            image.resolve(), dest.resolve(), (root / "private").resolve(), "baseline"
        )

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        times = list(pool.map(extract, files))
    print(f"{split}: {len(times)} volumes, {sum(times):.1f} summed reader seconds")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("split", choices=["pets", "imagenette", "caltech"])
    parser.add_argument("--jobs", type=int, choices=range(1, 9), default=4)
    args = parser.parse_args()
    run(args.root, args.output, args.split, args.jobs)
