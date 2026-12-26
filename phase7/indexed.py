"""Recover pre-indexed content directly from free NTFS clusters.

This mode needs a trusted pre-loss catalog. It makes no blind decisions or
claims of ownership. Every saved byte must map to a matching source sector.
"""

import argparse
import io
import json
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

from dissect.ntfs import NTFS

from baseline.carve import continuity
from benchmark.score import verify_copy
from benchmark.volume import BLOCK, allocated
from phase4.acceptance import invalid_xmp
from phase6.catalog import MAX_INDEX, STEP, Catalog, bounded, sha
from recover import read_image, validate_jpeg, volume_bitmap

PER_BLOCK = BLOCK // STEP
MAX_PROBES = 8_000_000


def placements(raw, bits, catalog):
    """Vote only within a logical cluster. Retain unique winners, never ties."""
    wanted = defaultdict(lambda: defaultdict(list))
    counts = {}
    for key, (size, parts) in catalog.entries.items():
        for i, check in enumerate(parts):
            logical, slot = divmod(i, PER_BLOCK)
            n = min(STEP, size - i * STEP)
            wanted[slot, n][check].append((key, logical))
            counts[key, logical] = slot + 1
    best = {}
    probes = 0
    budget = MAX_PROBES
    for block in range(len(raw) // BLOCK):
        if allocated(bits, block):
            continue
        start = block * BLOCK
        votes = Counter()
        for (slot, n), hashes in wanted.items():
            a = start + slot * STEP
            matches = hashes.get(sha(raw[a : a + n]), ())
            probes += 1 + len(matches)
            if probes > budget:
                raise ValueError(
                    "Too many sector comparisons. Use a smaller trusted catalog"
                )
            votes.update(matches)
        for token, hits in votes.items():
            count = counts[token]
            if 4 * hits < 3 * count:
                continue
            old = best.get(token)
            if old is None or hits > old[0]:
                best[token] = (hits, start)
            elif hits == old[0]:
                best[token] = (hits, None)
    # One cluster cannot support two different files or two offsets.
    use = Counter(pos for _, pos in best.values() if pos is not None)
    return {k: pos for k, (_, pos) in best.items() if pos is not None and use[pos] == 1}


def intervals(raw, key, entry, located):
    """Build maximal verified logical intervals. Do not bridge a gap."""
    size, parts = entry
    ranges = []
    for i, h in enumerate(parts):
        logical, slot = divmod(i, PER_BLOCK)
        start = located.get((key, logical))
        offset = i * STEP
        n = min(STEP, size - offset)
        if start is None:
            continue
        pos = start + slot * STEP
        if sha(raw[pos : pos + n]) != h:
            continue
        if not ranges or ranges[-1]["file_offset"] + ranges[-1]["bytes"] != offset:
            ranges.append({"file_offset": offset, "bytes": 0, "extents": []})
        spans = ranges[-1]["extents"]
        if spans and sum(spans[-1]) == pos:
            spans[-1][1] += n
        else:
            spans.append([pos, n])
        ranges[-1]["bytes"] += n
    return ranges


def write_entry(raw, key, entry, located, folder):
    size, _ = entry
    ranges = intervals(raw, key, entry, located)
    row = {"reference": key, "length": size, "status": "withheld", "parts": []}
    if not ranges or ranges[0]["file_offset"] != 0:
        return row
    full = ranges[0]["bytes"] == size
    for part in ranges:
        # Do not export a lone tiny matching tail as a partial.
        if not full and part["bytes"] < STEP:
            continue
        h = part["extents"][0][0]
        data = b"".join(raw[a : a + n] for a, n in part["extents"])
        verify_copy(raw, dict(part, header=h), data)
        checksum = sha(data)
        if full:
            if checksum != key:
                raise ValueError("Whole-file digest contradicts indexed sectors")
            validate_jpeg(data)
            strict = continuity(data)[0] == size and invalid_xmp(data) is None
            row.update(
                status="complete" if strict else "verified_bytes", strict_decoder=strict
            )
            name = key + (".jpg" if strict else ".verified")
        else:
            row["status"] = "partial"
            name = f"{key}-{part['file_offset']:08x}.partial"
        with (folder / name).open("xb") as f:
            f.write(data)
        row["parts"].append(dict(part, sha256=checksum, name=name))
    return row


def recover(image, index, out):
    catalog = Catalog(bounded(index, MAX_INDEX))
    raw = read_image(image)
    fs = NTFS(io.BytesIO(raw))
    if fs.cluster_size != BLOCK:
        raise ValueError("Expected 4 KiB clusters")
    bits = volume_bitmap(fs, len(raw))
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists() or out.is_symlink():
        raise FileExistsError(out)
    located = placements(raw, bits, catalog)
    with TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp) / "checked"
        stage.mkdir(mode=0o700)
        rows = [
            write_entry(raw, key, entry, located, stage)
            for key, entry in catalog.entries.items()
        ]
        report = {
            "schema": "q-recover-indexed-v1",
            "source_sha256": sha(raw),
            "inventory_sha256": catalog.digest,
            "counts": dict(Counter(r["status"] for r in rows)),
            "outputs": rows,
        }
        (stage / "report.json").write_text(json.dumps(report, indent=2) + "\n")
        if read_image(image) != raw or sha(bounded(index, MAX_INDEX)) != catalog.digest:
            raise ValueError("Input changed during verification")
        if out.exists() or out.is_symlink():
            raise FileExistsError(out)
        stage.rename(out)
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("image", "index", "out"):
        p.add_argument(k, type=Path)
    print(recover(**vars(p.parse_args()))["counts"])
