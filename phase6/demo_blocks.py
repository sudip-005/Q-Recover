"""Show whole, missing, corrupted and mismatched synthetic JPEGs on a disposable volume."""

import argparse
from pathlib import Path

from benchmark.volume import BLOCK, allocated, bitmap

from .catalog import make_index, sha
from .demo import build, sample
from .reader import recover
from .viewer import render


def demo(out):
    image, _, positions, photos = build(out)
    # An extra contiguous original, plus a single changed entropy bit in
    # the original two-run file. Preserve a known-good pre-damage catalog.
    extra = sample(5)
    photos.append(extra)
    paths = []
    for idx, data in enumerate(photos):
        p = out / f"original-{idx}.jpg"
        p.write_bytes(data)
        paths.append(p)
    index = out / "blocks.json"
    index.write_bytes(make_index(paths))
    bits = bitmap(image)
    raw = bytearray(image.read_bytes())
    start = next(
        i
        for i in range(positions[-1] // BLOCK + 100, len(raw) // BLOCK - 25)
        if all(not allocated(bits, j) for j in range(i, i + 24))
    )
    offset = start * BLOCK
    raw[offset : offset + len(extra)] = extra
    raw[positions[0] + BLOCK + 2302] ^= 1
    image.write_bytes(raw)
    folder = out / "indexed"
    r = recover(image, folder, block_index=index)
    rows = {row["header"]: row for row in r["outputs"]}
    damaged = rows[positions[0]]
    if (
        damaged.get("gaps") != [[6144, 512]]
        or len(damaged["parts"]) != 2
        or rows[offset].get("sha256") != sha(extra)
        or rows[positions[2]]["status"] != "rejected"
        or rows[positions[4]].get("index_result") != "prefix"
    ):
        raise ValueError("Unexpected demonstration outcome")
    for part in damaged["parts"]:
        a = part["file_offset"]
        if (folder / part["name"]).read_bytes() != photos[0][a : a + part["bytes"]]:
            raise ValueError("Incorrect range")
    render(r, folder, standalone_demo=out / "Q_Recover_Phase61_Demo.html")
    return r


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    print(demo(args.out)["counts"])
    print((args.out / "Q_Recover_Phase61_Demo.html").resolve())
