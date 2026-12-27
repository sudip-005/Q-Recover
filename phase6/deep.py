"""Bounded second pass for baseline JPEG headers spanning multiple clusters.

Decoder suspension alone supplies almost no information inside a long APP
segment. Walk declared lengths and test nested JPEG streams independently.
Only unique, uncontested results can enter review.
"""

from collections import Counter

from baseline import carve as jpeg
from benchmark.volume import BLOCK
from phase4.acceptance import invalid_xmp
from phase4.reader import extent_key

from .catalog import sha
from .metadata import suspect_clusters
from .screen import screen

PROBES = 8192
BYTE_LIMIT = 128 * 1024**2


def thumbnail(payload):
    """Read scalar JPEGInterchangeFormat and Length from EXIF IFD1 only."""
    if not payload.startswith(b"Exif\x00\x00"):
        return None
    tiff = payload[6:]
    order = {b"II*\x00": "little", b"MM\x00*": "big"}.get(tiff[:4])
    if order is None:
        return None

    def value(i, n=4):
        if i + n > len(tiff):
            raise IndexError
        return int.from_bytes(tiff[i : i + n], order)

    try:
        first = value(4)
        nxt = value(first + 2 + 12 * value(first, 2))
        if not nxt:
            return None
        count = value(nxt, 2)
        if nxt + 2 + 12 * count > len(tiff):
            return None
        fields = {}
        for i in range(nxt + 2, nxt + 2 + 12 * count, 12):
            tag = value(i, 2)
            if tag not in (513, 514):
                continue
            if tag in fields or value(i + 2, 2) != 4 or value(i + 4) != 1:
                return None
            fields[tag] = value(i + 8)
        if all(fields.values()) and len(fields) == 2:
            return 6 + fields[513], fields[514]
    except IndexError:
        pass
    return None


def viable(data):
    """Check even an incomplete marker chain without parsing beyond SOS."""
    pos = 2
    while pos < len(data):
        if data[pos] != 255:
            return False
        while pos < len(data) and data[pos] == 255:
            pos += 1
        if pos == len(data):
            return True
        m = data[pos]
        if m in (0, 0xD8, 0xD9) or 0xD0 <= m <= 0xD7:
            return False
        if pos + 3 > len(data):
            return True
        length = int.from_bytes(data[pos + 1 : pos + 3], "big")
        if length < 2:
            return False
        end = pos + length + 1
        if m in (0xE1, 0xED):
            declared = thumbnail(data[pos + 3 : end]) if m == 0xE1 else None
            if declared:
                off, n = declared
                start = pos + 3 + off
                if start + n > end or not jpeg.SOI.startswith(data[start : start + 3]):
                    return False
                if start + n <= len(data) and not jpeg._preview(
                    data[start : start + n], n
                ):
                    return False
            else:
                start = data.find(jpeg.SOI, pos + 3, end)
            if start >= 0:
                nested = data[start:end]
                if jpeg.scan_offset(nested) is not None:
                    size, _ = jpeg.continuity(nested)
                    if size < 0 or (size == 0 and end <= len(data)):
                        return False
        if m == 0xDA:
            break
        pos = end
    return invalid_xmp(data) is None


def blocks(spans):
    return {b for a, n in spans for b in range(a, a + n, BLOCK)}


def inside(data, spans, child):
    """Only suppress a thumbnail at the declared address and length."""
    h = child["header"]
    n = child["bytes"]
    logical = 0
    for a, size in spans:
        if a <= h and h + n <= a + size:
            pos = logical + h - a
            return any(
                m == 0xE1
                and start <= pos
                and pos + n <= end
                and thumbnail(data[start:end]) == (pos - start, n)
                for m, start, end in jpeg.header_segments(data)
            )
        logical += size
    return False


def find(raw, head, spans, locked, children, cap=PROBES):
    """Enumerate valid paths in the remaining run pool. Never rank an open tie."""
    options = []
    for a, n in spans:
        occupied = blocks([(a, n)])
        if (occupied - {head}) & locked:
            continue
        if raw.startswith(jpeg.SOI, a) and a != head and a not in children:
            continue
        options.append((a, n, occupied))
    stats = {"probes": 0, "bytes_probed": 0, "paths": 0, "cut": False}
    ends = {}

    def visit(data, path, taken):
        for a, n, used in options:
            if (
                (not path) != (a == head)
                or taken & used
                or len(data) + n > jpeg.MAX_BYTES
            ):
                continue
            if (
                stats["probes"] >= cap
                or stats["bytes_probed"] + len(data) + n > BYTE_LIMIT
            ):
                stats["cut"] = True
                return
            stats["probes"] += 1
            stats["bytes_probed"] += len(data) + n
            buf = data + raw[a : a + n]
            if not viable(buf):
                continue
            size, _ = jpeg.continuity(buf)
            if size == 0 and len(path) + 1 < jpeg.MAX_RUNS:
                visit(buf, path + [(a, n)], taken | used)
                if stats["cut"] or len(ends) > 1:
                    return
            if size <= len(data):
                continue
            exact = buf[:size]
            key = extent_key(path + [(a, size - len(data))])
            if key in ends or suspect_clusters(exact, key):
                continue
            _, second, third, interior = jpeg.edge_costs(exact)
            if (
                second > jpeg.MAX_SECOND_EDGE
                or third > jpeg.MAX_THIRD_EDGE
                or interior > jpeg.MAX_INTERIOR_EDGE
            ):
                continue
            if any(
                not inside(exact, key, c)
                for c in children.values()
                if blocks(c["extents"]) & blocks(key)
            ):
                continue
            ends[key] = exact
            stats["paths"] = len(ends)
            if len(ends) > 1:
                return

    visit(b"", [], set())
    if len(ends) != 1 or stats["cut"]:
        return None, stats
    return next(iter(ends.items())), stats


def refine(raw, bits, rows, folder, limit, check_bytes):
    pending = [
        r
        for r in rows
        if r["status"] == "partial"
        and r["reason"] in ("no_valid_path", "budget", "incomplete_search")
        and jpeg.scan_offset(raw[r["header"] : r["header"] + BLOCK]) is None
    ]
    if not pending:
        return
    spans = [(a, len(data)) for a, data in jpeg.metadata_extents(raw, bits, BLOCK)]
    if len(spans) > 256:
        for r in pending:
            r["retry"] = {"skipped": "too_many_runs"}
        return
    reserved = {r["header"] for r in rows}
    for r in rows:
        reserved.update(blocks(r["extents"]))
    proposals = {}
    claims = Counter()
    total = 0
    for row in pending:
        if total >= 8 * BYTE_LIMIT:
            row["retry"] = {"skipped": "volume_limit"}
            continue
        h = row["header"]
        children = {
            r["header"]: r
            for r in rows
            if r["status"] == "review"
            and any(p["header"] == h for p in r.get("possible_preview_of", []))
        }
        locked = reserved.copy()
        for child in children.values():
            locked.difference_update(blocks(child["extents"]))
        result, row["retry"] = find(raw, h, spans, locked, children)
        total += row["retry"]["bytes_probed"]
        if result:
            ranges, data = result
            used = blocks(ranges)
            claims.update(used)
            proposals[h] = (
                row,
                ranges,
                data,
                [c for c in children.values() if blocks(c["extents"]) & used],
            )
    for h, (row, ranges, data, nested) in proposals.items():
        if any(claims[b] > 1 for b in blocks(ranges)):
            row["retry"]["conflict"] = True
            continue
        check_bytes(raw, bits, {"header": h, "extents": ranges}, data, set())
        for child in nested:
            (folder / child["name"]).unlink()
            keep = {
                "header": child["header"],
                "beam": child["beam"],
                "status": "rejected",
                "reason": "embedded_preview",
                "parent": h,
                "extents": [],
            }
            child.clear()
            child.update(keep)
        (folder / row["name"]).unlink()
        name = f"review/{h:012x}.candidate"
        with (folder / name).open("xb") as f:
            f.write(data)
        visual = screen(data)
        warn = visual["score"] is not None and visual["score"] > limit
        row.update(
            name=name,
            status="review",
            reason="visual_anomaly" if warn else "metadata_retry",
            warning=warn,
            visual_check=visual,
            sha256=sha(data),
            bytes=len(data),
            extents=[list(r) for r in ranges],
        )
