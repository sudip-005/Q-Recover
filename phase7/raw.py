"""Experimental whole-image sector carver for small, authorized raw fixtures.

There is no allocation filter here. Never use this adapter on a live filesystem.
"""

import hashlib
import json
from pathlib import Path

from baseline import carve as jpeg
from recover import read_image

SECTOR = 512
CAP = 4096


def proposals(raw, head, runs, pool, used):
    # A complete contiguous stream requires no speculative joins.
    limit = min(head + jpeg.MAX_BYTES, len(raw))
    n, _ = jpeg.continuity(raw[head:limit])
    if n > 0:
        return [(head, n)], 1, 1
    first = runs[head]
    scan = jpeg.scan_offset(first)
    if not scan:
        return [], 1, 0
    starts = list(
        range(
            ((scan + SECTOR - 1) // SECTOR) * SECTOR,
            min(len(first), 256 * SECTOR) + 1,
            SECTOR,
        )
    )
    candidates = {}
    probes = 1
    if not starts:
        return [], probes, len(candidates)
    # Reserve room for adjacent swaps. A long entropy-compatible run ending
    # in EOI can survive far outside the local window in cluttered images.
    limit = (CAP - probes) // len(starts) - 1
    eligible = [
        p
        for p, chunk in runs.items()
        if not chunk.startswith(jpeg.SOI)
        and len(chunk) <= jpeg.MAX_BYTES
        and (b"\xff\xd9" in chunk or chunk.startswith(b"\xd9"))
        and not jpeg.foreign(chunk)
    ]
    local = set(pool[head])
    nearby = sorted((p for p in eligible if p in local), key=lambda p: abs(p - head))
    global_tails = sorted(eligible, key=lambda p: (-len(runs[p]), abs(p - head)))
    ends = list(dict.fromkeys(nearby[: limit // 2] + global_tails))[:limit]
    after = head + len(first)
    mid = runs.get(after, b"")[: jpeg.MAX_BYTES]
    # A repeated-byte filler can extend an otherwise plausible middle piece.
    # This is only a proposal boundary. The decoder still checks all bytes.
    for i in range(0, len(mid), SECTOR):
        chunk = mid[i : i + SECTOR]
        if chunk.count(chunk[:1]) == SECTOR:
            mid = mid[:i]
            break
    for split in reversed(starts):
        options = [[(head, split), (p, len(runs[p]))] for p in ends]
        if split < len(first) and mid and not mid.startswith(jpeg.SOI):
            options.append(
                [(head, split), (after, len(mid)), (head + split, len(first) - split)]
            )
        for parts in options:
            if probes >= CAP:
                return [], probes, len(candidates)
            if sum(size for _, size in parts) > jpeg.MAX_BYTES:
                continue
            data = b"".join(raw[a : a + size] for a, size in parts)
            n, _ = jpeg.continuity(data)
            probes += 1
            if n <= len(data) - parts[-1][1]:
                continue
            parts[-1] = (parts[-1][0], n - len(data) + parts[-1][1])
            physical = tuple(i for a, size in parts for i in range(a, a + size, SECTOR))
            if len(set(physical)) != len(physical) or used.intersection(physical):
                continue
            key = (physical, n)
            if key in candidates:
                continue
            if len(candidates) >= 32:
                return [], probes, len(candidates)
            peak, second, third, interior = jpeg.edge_costs(data[:n])
            if (
                second <= jpeg.MAX_SECOND_EDGE
                and third <= jpeg.MAX_THIRD_EDGE
                and interior <= jpeg.MAX_INTERIOR_EDGE
            ):
                candidates[key] = peak + second / 2 + third / 4
    order = sorted(candidates, key=candidates.get)
    if not order or (
        len(order) > 1 and candidates[order[1]] - candidates[order[0]] < jpeg.MIN_MARGIN
    ):
        return [], probes, len(candidates)
    sectors, n = order[0]
    return (
        [(p, min(SECTOR, n - i * SECTOR)) for i, p in enumerate(sectors)],
        probes,
        len(candidates),
    )


def run(image, out):
    raw = read_image(image)
    if len(raw) % SECTOR:
        raise ValueError("Unaligned sector image")
    bits = bytes((len(raw) // SECTOR + 7) // 8)
    runs = {}
    for a, chunk in jpeg.extents(raw, bits, SECTOR):
        runs.update(jpeg.split_extent(chunk, a, SECTOR))
    pool = jpeg.shortlist(runs, 64, 64)
    used = set()
    records = []
    out.mkdir()
    for h, data in runs.items():
        if not data.startswith(jpeg.SOI):
            continue
        extents, probes, alternatives = proposals(raw, h, runs, pool, used)
        sectors = [i for a, n in extents for i in range(a, a + n, SECTOR)]
        rec = {
            "header": h,
            "status": "rejected",
            "extents": [],
            "probes": probes,
            "plausible_paths": alternatives,
            "warning": alternatives > 1,
        }
        if extents and not used.intersection(sectors):
            used.update(sectors)
            name = f"{h:012x}.candidate"
            (out / name).write_bytes(b"".join(raw[a : a + n] for a, n in extents))
            rec.update(status="review", extents=extents, name=name)
        records.append(rec)
    (out / "report.json").write_text(
        json.dumps(
            {"source_sha256": hashlib.sha256(raw).hexdigest(), "outputs": records}
        )
        + "\n"
    )


if __name__ == "__main__":
    run(Path("/volume.img"), Path("/out/files"))
