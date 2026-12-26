"""Experimental whole-image sector carver for small, authorized raw fixtures.

There is no allocation filter here. Never use this adapter on a live filesystem.
"""

import json
from pathlib import Path

from baseline import carve as jpeg

SECTOR = 512
CAP = 4096


def proposals(raw, head, runs, pool, used):
    # Prefer contiguous, strict decodes. Otherwise require a unique completion
    # among the bounded two-run and adjacent transposition hypotheses.
    limit = min(head + jpeg.MAX_BYTES, len(raw))
    n, _ = jpeg.continuity(raw[head:limit])
    if n > 0:
        return [(head, n)], 1
    first = runs[head]
    scan = jpeg.scan_offset(first)
    if not scan:
        return [], 1
    starts = list(
        range(
            ((scan + SECTOR - 1) // SECTOR) * SECTOR,
            min(len(first), 256 * SECTOR) + 1,
            SECTOR,
        )
    )
    candidates = set()
    probes = 1
    # A misplaced middle piece may immediately follow the sector with EOI.
    ends = [
        p
        for p in pool[head]
        if b"\xff\xd9" in runs[p] and len(runs[p]) <= jpeg.MAX_BYTES
    ]
    after = head + len(first)
    mid = runs.get(after, b"")
    for split in reversed(starts):
        options = [[(head, split), (p, len(runs[p]))] for p in ends]
        if split < len(first) and mid and not mid.startswith(jpeg.SOI):
            options.append(
                [(head, split), (after, len(mid)), (head + split, len(first) - split)]
            )
        for parts in options:
            if probes >= CAP:
                return [], probes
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
            candidates.add((physical, n))
            if len(candidates) > 1:
                return [], probes
    if not candidates:
        return [], probes
    sectors, n = candidates.pop()
    return [(p, min(SECTOR, n - i * SECTOR)) for i, p in enumerate(sectors)], probes


def run(image, out):
    if not image.is_file() or not 0 < image.stat().st_size <= 256 * 1024**2:
        raise ValueError("Expected a small regular file")
    raw = image.read_bytes()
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
        extents, probes = proposals(raw, h, runs, pool, used)
        sectors = [i for a, n in extents for i in range(a, a + n, SECTOR)]
        rec = {"header": h, "status": "rejected", "extents": [], "probes": probes}
        if extents and not used.intersection(sectors):
            used.update(sectors)
            name = f"{h:012x}.candidate"
            (out / name).write_bytes(b"".join(raw[a : a + n] for a, n in extents))
            rec.update(status="review", extents=extents, name=name)
        records.append(rec)
    (out / "report.json").write_text(json.dumps({"outputs": records}) + "\n")


if __name__ == "__main__":
    run(Path("/volume.img"), Path("/out/files"))
