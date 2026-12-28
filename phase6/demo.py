"""Build a disposable NTFS demonstration with known synthetic originals."""

import argparse
import io
from pathlib import Path

import numpy as np
from PIL import Image

from benchmark.volume import BLOCK, SIZE, allocated, bitmap, format_volume

from .reader import recover, sha
from .viewer import render


def sample(seed):
    """Deterministic textured gradients with contours and an opaque APP15 identifier."""
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:360, 0:600]
    sky = np.array([44, 92, 119]) + (y[..., None] / 205) * np.array([212, 110, 20])
    sky[(x - 404) ** 2 + (y - 131) ** 2 < 55**2] = [255, 238, 181]
    for i, color in enumerate(
        ((191, 111, 78), (133, 79, 77), (55, 77, 84), (22, 48, 63))
    ):
        angle = rng.uniform(0, 7)
        ridge = (
            192
            + i * 38
            + 24 * np.sin(x / 83 + angle)
            + 12 * np.cos(x / 42)
            + 3 * np.cos(x / 8 + angle)
        )
        sky[y > ridge] = color
    rgb = np.clip(sky + rng.normal(0, 6, sky.shape[:2])[..., None], 0, 255).astype(
        "uint8"
    )
    stream = io.BytesIO()
    Image.fromarray(rgb).save(stream, format="JPEG", quality=90)
    raw = stream.getvalue()
    payload = bytes([seed]) * (BLOCK - 6)
    return (
        raw[:2]
        + b"\xff\xef"
        + (len(payload) + 2).to_bytes(2, "big")
        + payload
        + raw[2:]
    )


def build(out):
    out.mkdir(parents=True, mode=0o700, exist_ok=False)
    image = out / "example.img"
    format_volume(image)
    bits = bitmap(image)
    originals = [sample(i) for i in range(1, 5)]
    originals[-1] = b"\xff\xd8" + originals[-1][BLOCK:]
    full, first, donor, cut = originals
    # Split the intact stream, give the second header another JPEG's body,
    # and leave only the first two clusters of the fourth file.
    parts = [
        full[: 3 * BLOCK],
        full[3 * BLOCK :],
        first[:BLOCK],
        donor[BLOCK:],
        cut[: 2 * BLOCK],
    ]
    chunks = [(len(part) + BLOCK - 1) // BLOCK for part in parts]
    n = SIZE // BLOCK
    cursor = 1
    positions = []
    for part, count in zip(parts, chunks, strict=True):
        for start in range(cursor, n - count):
            if all(not allocated(bits, j) for j in range(start - 1, start + count + 1)):
                positions.append(start * BLOCK)
                with image.open("r+b") as stream:
                    stream.seek(start * BLOCK)
                    stream.write(part)
                cursor = start + count + 170
                break
        else:
            raise ValueError("Insufficient free clusters")
    inventory = out / "trusted.txt"
    inventory.write_text("".join(sha(x) + "\n" for x in originals))
    return image, inventory, positions, originals


def demo(out):
    image, inventory, pos, originals = build(out)
    review = recover(image, out / "review")
    result = recover(image, out / "checked", inventory)
    rows = {r["header"]: r for r in result["outputs"]}
    expected = {
        pos[0]: ("complete", "inventory_match"),
        pos[2]: ("rejected", "inventory_mismatch"),
    }
    join = originals[1][:BLOCK] + originals[2][BLOCK:]
    if (
        any((rows[h]["status"], rows[h]["reason"]) != v for h, v in expected.items())
        or rows[pos[2]]["candidate_sha256"] != sha(join)
        or rows[pos[4]]["status"] != "partial"
        or rows[pos[4]]["sha256"] != sha(originals[3][:BLOCK])
        or rows[pos[0]]["sha256"] != sha(originals[0])
        or review["counts"]["review"] != 2
    ):
        raise ValueError("Unexpected demo result")
    render(result, out / "checked", standalone_demo=out / "Q_Recover_Phase6_Demo.html")
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    out = p.parse_args().out
    print(demo(out)["counts"])
    print((out / "checked/index.html").resolve())
