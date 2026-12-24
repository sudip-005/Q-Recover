"""Cluster-aligned baseline for small, controlled NTFS volume images."""

import ctypes
import hashlib
import io
import json
import math
from collections import Counter
from itertools import pairwise
from pathlib import Path

from dissect.ntfs import NTFS
from PIL import Image

from recover import validate_jpeg

SOI = b"\xff\xd8\xff"
BEAM = 4
RETRY_BEAM = 24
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
_preview = _decoder.valid_preview
_preview.argtypes = (ctypes.c_char_p, ctypes.c_ulong)
_preview.restype = ctypes.c_int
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
            if not valid_previews(exact):
                return -1, seam.value
        except (ValueError, OSError, SyntaxError):
            return -1, seam.value
    return size, seam.value


def header_segments(data):
    """Walk length-delimited JPEG segments, stopping at scan data."""

    pos = 2
    while pos < len(data):
        if data[pos] != 255:
            return
        while pos < len(data) and data[pos] == 255:
            pos += 1
        if pos + 3 > len(data):
            return
        marker = data[pos]
        size = int.from_bytes(data[pos + 1 : pos + 3], "big")
        if size < 2:
            return
        end = pos + size + 1
        if end > len(data):
            return
        yield marker, pos + 3, end
        pos = end
        if marker == 0xDA:
            return


def scan_offset(data):
    """Find the SOS payload end without interpreting marker bytes in APP data."""
    for marker, _, end in header_segments(data):
        if marker == 0xDA:
            return end
    return None


def valid_previews(data):
    """Check JPEG thumbnails in Photoshop APP13 resources independently."""
    signature = b"Photoshop 3.0\0"
    for marker, start, end in header_segments(data):
        if marker != 0xED or not data.startswith(signature, start, end):
            continue
        pos = start + len(signature)
        while pos + 7 <= end and data.startswith(b"8BIM", pos):
            kind = int.from_bytes(data[pos + 4 : pos + 6], "big")
            # Even-padded Pascal resource name followed by a 32-bit size.
            name = data[pos + 6] + 1
            length = pos + 6 + name + (name & 1)
            body = length + 4
            if body > end:
                return False
            n = int.from_bytes(data[length:body], "big")
            if body + n > end:
                return False
            if kind in (0x0409, 0x040C):
                if n < 28:
                    return False
                if int.from_bytes(data[body : body + 4], "big") == 1:
                    size = int.from_bytes(data[body + 20 : body + 24], "big")
                    if not size or size > n - 28:
                        return False
                    thumb = data[body + 28 : body + 28 + size]
                    # Do not recurse into nested metadata.
                    if not _preview(thumb, size):
                        return False
            pos = body + n + (n & 1)
    return True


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
            yield from split_metadata(start, data, block)
            return
        first = (scan + block - 1) // block * block
    begin = 0
    for pos in range(first, len(data), block):
        chunk = data[pos : pos + block]
        if foreign(chunk):
            if pos > begin:
                yield start + begin, data[begin:pos]
            begin = pos + block
        elif b"\xff\xd9" in chunk or (pos and data[pos - 1 : pos + 1] == b"\xff\xd9"):
            # Two surviving tails can share an unallocated extent.
            yield start + begin, data[begin : pos + block]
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


def shortlist(runs, forward=FORWARD, backward=BACKWARD):
    """Freeze candidate edges before decoding or ranking any joins."""
    from bisect import bisect_left, bisect_right

    tails = sorted(k for k, v in runs.items() if not v.startswith(SOI))
    pool = {}
    for pos in runs:
        i, j = bisect_left(tails, pos), bisect_right(tails, pos)
        pool[pos] = tails[max(0, i - backward) : i] + tails[j : j + forward]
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
            yield distance - peak - second / 2 - third / 4, order, size


def search(head, runs, pool, block, used, *, width=BEAM):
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
                    pending.append((value, path + (b,), distance))
        ranked = sorted(finalists(complete, runs, pool, block), reverse=True)
        if ranked:
            best, path, size = ranked[0]
            if len(ranked) > 1 and best - ranked[1][0] < MIN_MARGIN:
                break  # Two plausible endings. Preserve only unambiguous source bytes.
            # Recheck nonlocal winners before reserving another file's
            # fragments. A narrow beam can miss a stronger continuation.
            if width < RETRY_BEAM and any(
                b < a or any(a < c < b and c not in used for c in pool[a])
                for a, b in pairwise(path)
            ):
                return search(head, runs, pool, block, used, width=RETRY_BEAM)
            return path, size
        if not pending:
            break
        # Reserve a slot for local continuity, even for high-contrast photos.
        nearest = max(pending, key=lambda item: item[2])
        choices = [nearest] + [
            item for item in sorted(pending, reverse=True) if item is not nearest
        ][: width - 1]
        # Retain bytes for selected paths only, never the entire frontier.
        beam = [
            (cost, path, b"".join(runs[p] for p in path)) for _, path, cost in choices
        ]
    # Only export the initial contiguous bytes when no complete path survives.
    return (head,), 0


def uniform_bytes(chunk):
    """Pearson statistic for 256 equal-probability byte values."""
    if len(chunk) < 2048:
        return False
    counts = Counter(chunk)
    statistic = 256 * sum(n * n for n in counts.values()) / len(chunk) - len(chunk)
    return abs(statistic - 255) <= 3 * math.sqrt(2 * 255)


def random_residue(chunk):
    """Likely unrelated bytes, with numerous unescaped JPEG markers."""
    return (
        chunk.count(b"\xff") - chunk.count(b"\xff\x00") >= 4
        and chunk.count(b"\xff\x00") <= 1
        and uniform_bytes(chunk)
    )


def metadata_extents(raw, bits, block):
    """Split random residue without treating XML or embedded previews as scans."""
    for start, data in extents(raw, bits, block):
        yield from split_metadata(start, data, block)


def split_metadata(start, data, block):
    """Preserve opaque metadata without hiding later candidate tails."""
    begin = 0
    for pos in range(0, len(data), block):
        chunk = data[pos : pos + block]
        # Only suspect high-diversity binary clusters containing many
        # unescaped FF bytes. JPEG thumbnails use FF00 stuffing.
        # Repeated plain-text records can interrupt metadata. Keep
        # XML tags and whitespace-only XMP padding as candidates.
        records = (
            chunk.count(b"\n") >= 4
            and b"<" not in chunk
            and b">" not in chunk
            and len(chunk.strip()) > block // 2
            and all(32 <= c < 127 or c in (9, 10, 13) for c in chunk)
        )
        if chunk.startswith(SOI) or not (records or random_residue(chunk)):
            continue
        if pos > begin:
            yield start + begin, data[begin:pos]
        begin = pos + block
    if begin < len(data):
        yield start + begin, data[begin:]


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
        for a, data in metadata_extents(raw, bits, block)
        if all(c not in claimed for c in range(a, a + len(data), block))
    }
    used = set()
    fallback = {}
    # Rebuild the pool after resolving collisions between incomplete
    # headers. Long APP segments may have no usable scan signal yet.
    for width in (BEAM, RETRY_BEAM):
        available = {a: v for a, v in coarse.items() if a not in used}
        pool = shortlist(available, RETRY_FORWARD, RETRY_FORWARD)
        for head in pending:
            if head not in available:
                continue
            path, size = search(head, available, pool, block, used, width=width)
            if size:
                used.update(path)
                found[head] = path, size
                fallback[head] = coarse
    return fallback


def backward_conflict(path, unresolved):
    """A late reverse jump can borrow the tail of an unresolved file.

    In the last, widest search we let earlier unresolved headers keep
    priority over their forward continuations. A header cannot compete
    against itself. Resolved files have already reserved their runs.
    """
    return any(
        b < other < a and other != path[0]
        for a, b in pairwise(path)
        if b < a
        for other in unresolved
    )


def retry_false_endings(runs, found, sources, block):
    """Try a boundary before random data containing an accidental EOI.

    Only reconsider unresolved paths after normal and metadata searches.
    A genuine EOI followed by random slack keeps its original priority.
    """
    pending = {h for h, (path, size) in found.items() if path and not size}
    if not pending:
        return []
    claimed = {
        c
        for h, (path, size) in found.items()
        if size
        for a in path
        for c in range(a, a + len(sources.get(h, runs)[a]), block)
    }
    available = {}
    trimmed = set()
    for pos, data in runs.items():
        if any(c in claimed for c in range(pos, pos + len(data), block)):
            continue
        if (
            not data.startswith(SOI)
            and len(data) > block
            and b"\xff\xd9" in data[-block:]
            and random_residue(data[-block:])
        ):
            data = data[:-block]
            trimmed.add(pos)
        available[pos] = data
    if not trimmed:
        return []
    pool = shortlist(available, RETRY_FORWARD, RETRY_FORWARD)
    used = set()
    recovered = []
    for head in sorted(pending):
        if head not in available:
            continue
        path, size = search(head, available, pool, block, used, width=RETRY_BEAM)
        if size and trimmed.intersection(path) and not backward_conflict(path, pending):
            found[head] = path, size
            sources[head] = available
            used.update(path)
            pending.remove(head)
            recovered.append(head)
    return recovered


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

    # Once easy claims have been resolved, widen the beam on the
    # remaining candidates. Include long backward jumps on small pools.
    unclaimed = {a: v for a, v in runs.items() if a not in used}
    later = shortlist(unclaimed, RETRY_FORWARD, RETRY_FORWARD)
    unresolved = {h for h, (_, size) in found.items() if not size}
    withheld = []
    for head, (path, size) in found.items():
        if path and not size and head in later:
            path, size = search(head, unclaimed, later, block, used, width=RETRY_BEAM)
            if size and backward_conflict(path, unresolved):
                withheld.append(head)
                continue
            if size:
                unresolved.remove(head)
                used.update(path)
                found[head] = path, size
    fallback = metadata_paths(raw, bits, block, runs, found)
    metadata_recovered = list(fallback)
    false_endings = retry_false_endings(runs, found, fallback, block)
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
        "remaining_pool": later,
        "withheld_conflicts": withheld,
        "metadata_recovered": metadata_recovered,
        "false_endings_recovered": false_endings,
        "outputs": results,
    }
    (output / "report.json").write_text(json.dumps(report) + "\n")
    return report
