"""Cluster-aligned baseline for small, controlled NTFS volume images."""

import ctypes
import hashlib
import io
import json
import math
from itertools import pairwise
from pathlib import Path

from dissect.ntfs import NTFS
from PIL import Image

from recover import validate_jpeg

SOI = b"\xff\xd8\xff"
BEAM = 4
MAX_RUNS = 8
MAX_BYTES = 4 * 1024**2
FORWARD = 16
RETRY_FORWARD = 32
BACKWARD = 8
MAX_SECOND_EDGE = 40.0
MAX_THIRD_EDGE = 16.0
MAX_INTERIOR_EDGE = 48.0
MIN_MARGIN = 2.0

_decoder = ctypes.CDLL(str(Path(__file__).with_name("decoder.so")))
_edge = _decoder.block_edge_profile
_edge.argtypes = (
    ctypes.c_char_p,
    ctypes.c_size_t,
    ctypes.c_size_t,
    ctypes.POINTER(ctypes.c_double),
)
_edge.restype = None
_probe = _decoder.inspect_prefix
_probe.argtypes = (ctypes.c_char_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_double))
_probe.restype = ctypes.c_long


def continuity(data):
    """Return (state, peak row change). State is -1 for invalid, 0 for open or exact EOI length."""
    seam = ctypes.c_double()
    size = _probe(data, len(data), ctypes.byref(seam))
    if size > 0:
        try:
            exact = data[:size]
            # Require the same decoder result without trailing disk slack.
            if (
                size != len(data)
                and _probe(exact, size, ctypes.byref(ctypes.c_double())) != size
            ):
                return -1, seam.value
            validate_jpeg(exact)
        except (ValueError, OSError, SyntaxError):
            return -1, seam.value
    return size, seam.value


def scan_offset(data):
    """Find the SOS payload end without interpreting marker bytes in APP data."""
    pos = 2
    while pos < len(data):
        if data[pos] != 255:
            return None
        while pos < len(data) and data[pos] == 255:
            pos += 1
        if pos + 3 > len(data):
            return None
        marker = data[pos]
        size = int.from_bytes(data[pos + 1 : pos + 3], "big")
        if size < 2:
            return None
        pos += size + 1
        if marker == 0xDA:
            return pos if pos <= len(data) else None
    return None


def foreign(chunk):
    """A baseline entropy stream can contain FF00, restart markers and EOI."""
    if len(chunk) >= 512 and all(32 <= c < 127 or c in (9, 10, 13) for c in chunk):
        return True
    pos = 0
    while True:
        pos = chunk.find(b"\xff", pos)
        if pos < 0:
            return False
        while pos < len(chunk) and chunk[pos] == 255:
            pos += 1
        if pos == len(chunk):
            return False
        marker = chunk[pos]
        if marker == 0xD9:
            return False
        if marker and not 0xD0 <= marker <= 0xD7:
            return True
        pos += 1


def split_extent(data, start, block):
    """Remove incompatible clusters even when there is no zero padding."""
    first = 0
    if data.startswith(SOI):
        scan = scan_offset(data)
        # Incomplete headers are handled by the strict decoder, never by
        # scanning EXIF thumbnails or tables as entropy.
        if scan is None:
            yield start, data
            return
        first = (scan + block - 1) // block * block
    begin = 0
    for pos in range(first, len(data), block):
        chunk = data[pos : pos + block]
        if foreign(chunk):
            if pos > begin:
                yield start + begin, data[begin:pos]
            begin = pos + block
    if begin < len(data):
        yield start + begin, data[begin:]


def extents(raw, bits, block):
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


def guided_extent(start, data, block):
    """Back up to the last viable cluster boundary on a decoder contradiction."""
    if (
        not data.startswith(SOI)
        or len(data) <= block
        or len(data) > MAX_BYTES
        or scan_offset(data) is None
        or continuity(data)[0] >= 0
    ):
        yield start, data
        return
    # Narrow the first hard failure; never remove bytes from the middle of
    # a cluster or accept a file using the decoder's error concealment.
    lo, hi = 0, len(data) // block
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if continuity(data[: mid * block])[0] < 0:
            hi = mid
        else:
            lo = mid
    if not lo:
        yield start, data
        return
    yield start, data[: lo * block]
    if hi * block < len(data):
        yield start + hi * block, data[hi * block :]


def segments(raw, bits, block):
    """Split at nonzero data that cannot continue a baseline JPEG scan."""
    for start, data in extents(raw, bits, block):
        for pos, chunk in split_extent(data, start, block):
            yield from guided_extent(pos, chunk, block)


def shortlist(runs, forward=FORWARD):
    """Freeze candidate edges before decoding or ranking any joins."""
    from bisect import bisect_left, bisect_right

    tails = sorted(k for k, v in runs.items() if not v.startswith(SOI))
    pool = {}
    for pos in runs:
        i, j = bisect_left(tails, pos), bisect_right(tails, pos)
        pool[pos] = tails[max(0, i - BACKWARD) : i] + tails[j : j + forward]
    return pool


def proximity(start, end, other, other_end, block):
    gap = max(other - end, start - other_end, 0) / block
    return -math.log1p(gap) - (0.75 if other < start else 0.0)


def edge_costs(data):
    """Return three peak row changes and the strongest interior change."""
    with Image.open(io.BytesIO(data), formats=["JPEG"]) as photo:
        rgb = photo.convert("RGB")
        edges = (ctypes.c_double * 4)()
        _edge(rgb.tobytes(), rgb.width, rgb.height, edges)
        return tuple(edges)


def finalists(complete, runs, pool, block):
    """Check alternate orders that may have fallen out of the prefix beam."""
    seen = set()
    for path in complete:
        orders = [path]
        for i in range(1, len(path) - 2):
            orders.append(path[:i] + (path[i + 1], path[i]) + path[i + 2 :])
        for order in orders:
            if order in seen:
                continue
            seen.add(order)
            links = list(pairwise(order))
            if not all(b in pool[a] for a, b in links):
                continue
            data = b"".join(runs[pos] for pos in order)
            size = complete.get(order)
            if size is None:
                size, _ = continuity(data)
            if size <= len(data) - len(runs[order[-1]]):
                continue
            peak, second, third, interior = edge_costs(data[:size])
            # One sharp edge can be a genuine image border.
            if (
                second > MAX_SECOND_EDGE
                or third > MAX_THIRD_EDGE
                or interior > MAX_INTERIOR_EDGE
            ):
                continue
            distance = sum(
                proximity(a, a + len(runs[a]), b, b + len(runs[b]), block)
                for a, b in links
            )
            yield distance - peak - second / 2, order, size


def search(head, runs, pool, block, used):
    prefix = runs[head]
    state, initial = continuity(prefix)
    if state > 0:
        return (head,), state
    if state < 0:
        return (), 0
    beam = [(0.0, (head,), prefix)]
    for _ in range(MAX_RUNS - 1):
        pending, complete = [], {}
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
                    complete[path + (b,)] = size
                else:
                    pending.append((value, path + (b,), joined, distance))
        ranked = sorted(finalists(complete, runs, pool, block), reverse=True)
        if ranked:
            best, path, size = ranked[0]
            if len(ranked) > 1 and best - ranked[1][0] < MIN_MARGIN:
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


def metadata_paths(raw, bits, block, runs, found):
    """Retry incomplete APP segments without applying scan rules to opaque bytes."""
    pending = [
        head
        for head, (_, size) in found.items()
        if not size and scan_offset(runs[head]) is None
    ]
    if not pending:
        return {}
    claimed = {
        c
        for path, size in found.values()
        if size
        for a in path
        for c in range(a, a + len(runs[a]), block)
    }
    # Avoid overlapping any primary reconstruction, including split runs.
    coarse = {
        a: data
        for a, data in extents(raw, bits, block)
        if all(c not in claimed for c in range(a, a + len(data), block))
    }
    pool = shortlist(coarse, RETRY_FORWARD)
    used = set()
    fallback = {}
    for head in pending:
        if head not in coarse:
            continue
        path, size = search(head, coarse, pool, block, used)
        if size:
            used.update(path)
            found[head] = path, size
            fallback[head] = coarse
    return fallback


def carve(image, output):
    if not image.is_file() or image.stat().st_size > 256 * 1024**2:
        raise ValueError("Expected a regular NTFS fixture up to 256 MiB")
    raw = image.read_bytes()
    vol = NTFS(io.BytesIO(raw))
    bits = vol.mft.get("$Bitmap").open().read()
    block = vol.cluster_size
    runs = dict(segments(raw, bits, block))
    pool = shortlist(runs)
    extended = shortlist(runs, RETRY_FORWARD)
    wider = extended != pool
    output.mkdir(exist_ok=False)
    used, results = set(), []
    found = {}
    for head, data in runs.items():
        if data.startswith(SOI):
            path, size = search(head, runs, pool, block, used)
            found[head] = path, size, len(used)
            if size:
                used.update(path)
    # Search farther only after easy completions have reserved their runs.
    retries = []
    for head, (path, size, occupied) in found.items():
        if path and not size and (len(used) > occupied or wider):
            retries.append(head)
            path, size = search(head, runs, extended, block, used)
            if size:
                used.update(path)
        found[head] = path, size

    fallback = metadata_paths(raw, bits, block, runs, found)
    for head, (path, size) in found.items():
        source = fallback.get(head, runs)
        data = source[head]
        if not path:
            results.append({"header": head, "status": "rejected", "extents": []})
            continue
        name = f"{head:012x}" + (".jpg" if size else ".partial")
        # Partial exports stop at the first cluster. Never append a
        # speculative continuation to a partial file.
        remaining = size or min(len(data), block)
        extents = []
        with (output / name).open("xb") as dst:
            for pos in path:
                chunk = source[pos][:remaining]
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
        "retry_pool": extended,
        "retried": retries,
        "metadata_recovered": list(fallback),
        "outputs": results,
    }
    (output / "report.json").write_text(json.dumps(report) + "\n")
    return report
