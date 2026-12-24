"""Cluster-aligned baseline for small, controlled NTFS volume images."""

import ctypes
import hashlib
import io
import json
import math
from pathlib import Path

from dissect.ntfs import NTFS

from recover import validate_jpeg

SOI = b"\xff\xd8\xff"
BEAM = 4
MAX_RUNS = 8
MAX_BYTES = 4 * 1024**2
FORWARD = 16
BACKWARD = 8

_probe = ctypes.CDLL(str(Path(__file__).with_name("decoder.so"))).inspect_prefix
_probe.argtypes = (ctypes.c_char_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_double))
_probe.restype = ctypes.c_long


def continuity(data):
    """Return (state, peak row change). State is -1 for invalid, 0 for open or exact EOI length."""
    seam = ctypes.c_double()
    size = _probe(data, len(data), ctypes.byref(seam))
    if size > 0:
        try:
            validate_jpeg(data[:size])
        except (ValueError, OSError, SyntaxError):
            return -1, seam.value
    return size, seam.value


def segments(raw, bits, block):
    """Split free space at allocated clusters, zero clusters and new headers."""
    zero = bytes(block)
    start = None
    for i in range(len(raw) // block):
        offset = i * block
        chunk = raw[offset : offset + block]
        gap = bits[i // 8] & (1 << (i % 8)) or chunk == zero
        if start is not None and (gap or chunk.startswith(SOI)):
            yield start, raw[start:offset]
            start = None
        if not gap and start is None:
            start = offset
    if start is not None:
        yield start, raw[start : len(raw) // block * block]


def shortlist(runs):
    """Freeze candidate edges before decoding or ranking any joins."""
    from bisect import bisect_left, bisect_right

    tails = sorted(k for k, v in runs.items() if not v.startswith(SOI))
    pool = {}
    for pos in runs:
        i, j = bisect_left(tails, pos), bisect_right(tails, pos)
        pool[pos] = tails[max(0, i - BACKWARD) : i] + tails[j : j + FORWARD]
    return pool


def proximity(start, end, other, other_end, block):
    gap = max(other - end, start - other_end, 0) / block
    return -math.log1p(gap) - (0.75 if other < start else 0.0)


def search(head, runs, pool, block, used):
    prefix = runs[head]
    state, initial = continuity(prefix)
    if state > 0:
        return (head,), state
    if state < 0:
        return (), 0
    beam = [(0.0, (head,), prefix)]
    for _ in range(MAX_RUNS - 1):
        pending, complete = [], []
        for score, path, data in beam:
            a = path[-1]
            for b in pool[a]:
                if b in path or b in used or len(data) + len(runs[b]) > MAX_BYTES:
                    continue
                joined = data + runs[b]
                size, seam = continuity(joined)
                if size < 0:
                    continue
                distance = score + proximity(
                    a, a + len(runs[a]), b, b + len(runs[b]), block
                )
                value = distance - max(0, seam - initial) / 6
                if size > 0:
                    complete.append((value, path + (b,), size))
                else:
                    pending.append((value, path + (b,), joined, distance))
        if complete:
            complete.sort(reverse=True)
            best, path, size = complete[0]
            if len(complete) > 1 and best - complete[1][0] < 2.0:
                break  # Two plausible endings. Preserve only unambiguous source bytes.
            return path, size
        if not pending:
            break
        # Reserve a slot for local continuity, even for high-contrast photos.
        nearest = max(pending, key=lambda item: item[3])
        choices = [nearest] + [
            item for item in sorted(pending, reverse=True) if item is not nearest
        ][: BEAM - 1]
        beam = [(cost, path, data) for _, path, data, cost in choices]
    # Only export the initial contiguous bytes when no complete path survives.
    return (head,), 0


def carve(image, output):
    if not image.is_file() or image.stat().st_size > 256 * 1024**2:
        raise ValueError("Expected a regular NTFS fixture up to 256 MiB")
    raw = image.read_bytes()
    vol = NTFS(io.BytesIO(raw))
    bits = vol.mft.get("$Bitmap").open().read()
    block = vol.cluster_size
    runs = dict(segments(raw, bits, block))
    pool = shortlist(runs)
    output.mkdir(exist_ok=False)
    used, results = set(), []
    for head, data in runs.items():
        if not data.startswith(SOI):
            continue
        path, size = search(head, runs, pool, block, used)
        if not path:
            results.append({"header": head, "status": "rejected", "extents": []})
            continue
        used.update(path)
        name = f"{head:012x}" + (".jpg" if size else ".partial")
        remaining = size or len(data)
        extents = []
        with (output / name).open("xb") as dst:
            for pos in path:
                chunk = runs[pos][:remaining]
                dst.write(chunk)
                extents.append([pos, len(chunk)])
                remaining -= len(chunk)
        results.append(
            {
                "header": head,
                "status": "complete" if size else "partial",
                "name": name,
                "extents": extents,
            }
        )
    report = {
        "source_sha256": hashlib.sha256(raw).hexdigest(),
        "block": block,
        "runs": {k: len(v) for k, v in runs.items()},
        "pool": pool,
        "outputs": results,
    }
    (output / "report.json").write_text(json.dumps(report) + "\n")
    return report
