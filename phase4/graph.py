"""Static candidate export. This module never accepts answers or original files."""

import io
import math
from pathlib import Path

import numpy as np
from dissect.ntfs import NTFS

from baseline import carve as jpeg

BLOCK = 4096
LIMIT = 256
NODE = (
    "header",
    "end",
    "length",
    "entropy",
    "stuff",
    "restart",
    "zeros",
    *(f"bin{i}" for i in range(16)),
)
EDGE = (
    "stop",
    "gap",
    "back",
    "nearest",
    "length_delta",
    "hist_delta",
    "entropy_delta",
    "stuff_delta",
    "boundary_delta",
    "can_probe",
    "invalid",
    "finished",
    "seam",
)


def ranges(raw, bits):
    primary = dict(jpeg.segments(raw, bits, BLOCK))
    spans = {(k, len(v)) for k, v in primary.items()}
    spans.update((k, len(v)) for k, v in jpeg.metadata_extents(raw, bits, BLOCK))
    for k, v in primary.items():
        last = v[-BLOCK:]
        if (
            len(v) > BLOCK
            and not v.startswith(jpeg.SOI)
            and b"\xff\xd9" in last
            and jpeg.random_residue(last)
        ):
            spans.add((k, len(v) - BLOCK))
    if len(spans) > LIMIT or any(n > jpeg.MAX_BYTES for _, n in spans):
        raise ValueError("Graph exceeds small-fixture limits")
    return sorted(spans), jpeg.shortlist(primary)


def histogram(data):
    h = np.bincount(np.frombuffer(data, dtype=np.uint8), minlength=256) / len(data)
    return h.reshape(16, 16).sum(axis=1), -float(h[h > 0] @ np.log2(h[h > 0]))


def describe(data):
    h, entropy = histogram(data)
    density = BLOCK / len(data)
    row = [
        data.startswith(jpeg.SOI),
        b"\xff\xd9" in data[-BLOCK:],
        math.log1p(1 / density),
        entropy,
        data.count(b"\xff\x00") * density,
        sum(data.count(bytes([255, i])) for i in range(208, 216)) * density,
        data.count(b"\0") / len(data),
        *h,
    ]
    return row, histogram(data[:1024])[0], histogram(data[-1024:])[0]


def graph(raw):
    fs = NTFS(io.BytesIO(raw))
    if fs.cluster_size != BLOCK:
        raise ValueError("Expected 4 KiB clusters")
    spans, pool = ranges(raw, fs.mft.get("$Bitmap").open().read())
    data = [raw[k : k + n] for k, n in spans]
    desc = [describe(v) for v in data]
    x = np.array([d[0] for d in desc], dtype=np.float32).reshape(-1, len(NODE))
    pairs = []
    conflicts = []
    features = []
    calls = 0
    for i, (a, n) in enumerate(spans):
        # A self-edge encodes the stop action. It never appends bytes.
        pairs.append((i, i))
        features.append([1] + [0] * (len(EDGE) - 1))
        targets = []
        for j, (b, m) in enumerate(spans):
            if a < b + m and b < a + n:
                if i < j:
                    conflicts.append((i, j))
            elif not x[j, 0] and n + m <= jpeg.MAX_BYTES:
                targets.append((max(b - a - n, a - b - m) // BLOCK, j))
        if not targets:
            continue
        nearest = min(targets)[0]
        for gap, j in targets:
            b, m = spans[j]
            probe = bool(x[i, 0])
            state, seam = 0, 0.0
            if probe:
                state, seam = jpeg.continuity(data[i] + data[j])
                calls += 1
            diff = np.abs(x[i] - x[j])
            pairs.append((i, j))
            features.append(
                [
                    0,
                    math.log1p(gap),
                    b < a,
                    gap == nearest,
                    diff[2],
                    diff[7:].sum(),
                    diff[3],
                    diff[4],
                    np.abs(desc[i][2] - desc[j][1]).sum(),
                    probe,
                    state < 0,
                    state > n,
                    math.log1p(seam),
                ]
            )
    return {
        "spans": np.asarray(spans, dtype=np.int64).reshape(-1, 2),
        "conflicts": np.asarray(conflicts, dtype=np.int64).reshape(-1, 2),
        "initial": np.asarray(
            [(a, b) for a in pool for b in pool[a]], dtype=np.int64
        ).reshape(-1, 2),
        "x": x,
        "edges": np.asarray(pairs, dtype=np.int64).reshape(-1, 2).T,
        "attr": np.asarray(features, dtype=np.float32).reshape(-1, len(EDGE)),
        "calls": np.array(calls),
    }


def read_volume(path):
    if not path.is_file() or path.stat().st_size > 256 * 1024**2:
        raise ValueError("Expected a regular small NTFS image")
    return path.read_bytes()


if __name__ == "__main__":
    import sys

    with Path(sys.argv[2]).open("xb") as f:
        np.savez_compressed(f, **graph(read_volume(Path(sys.argv[1]))))
