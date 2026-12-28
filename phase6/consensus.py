"""Compare three acquisitions of one stationary volume without an inventory."""

import io
from itertools import combinations

from dissect.ntfs import NTFS

from benchmark.volume import BLOCK, allocated
from phase4.graph import read_volume
from recover import volume_bitmap

from .catalog import STEP, sha
from .corroboration import read_again


def choose(sectors):
    """Use a whole observed sector only if every byte has majority support."""
    a, b, c = sectors
    if not len(a) == len(b) == len(c) == STEP:
        raise ValueError("Expected three complete sectors")
    if a == b or a == c:
        return a
    if b == c:
        return b
    # Distinct transient faults may affect different bytes in the same sector.
    for observed in sectors:
        if all(
            x == y or x == z
            for x, y, z in zip(
                observed, *[s for s in sectors if s != observed], strict=True
            )
        ):
            return observed
    raise ValueError("No observed sector has majority support")


def combine(reads, bits):
    if len(reads) != 3 or len({len(r) for r in reads}) != 1 or len(reads[0]) % STEP:
        raise ValueError("Expected three equal aligned images")
    result = bytearray(reads[0])
    differences = []
    for off in range(0, len(result), BLOCK):
        chunks = [r[off : off + BLOCK] for r in reads]
        if chunks[0] == chunks[1] == chunks[2]:
            continue
        if off == 0 or off + BLOCK > len(result) or allocated(bits, off // BLOCK):
            raise ValueError("Changes outside free space")
        for j in range(0, BLOCK, STEP):
            sectors = [chunk[j : j + STEP] for chunk in chunks]
            if sectors[0] == sectors[1] == sectors[2]:
                continue
            chosen = choose(sectors)
            sources = [k for k, s in enumerate(sectors) if s == chosen]
            changed = [
                sum(x != y for x, y in zip(s, chosen, strict=True)) for s in sectors
            ]
            if max(changed) > 16 or len(differences) >= 4096:
                raise ValueError("Differences exceed the stationary read policy")
            differences.append(
                {"offset": off + j, "sources": sources, "changed_bytes": changed}
            )
            result[off + j : off + j + STEP] = chosen
    return bytes(result), differences


def acquire(paths):
    if len(paths) != 3 or any(a.samefile(b) for a, b in combinations(paths, 2)):
        raise ValueError("Supply three separate acquisitions")
    first = read_volume(paths[0])
    fs = NTFS(io.BytesIO(first))
    if fs.cluster_size != BLOCK:
        raise ValueError("Expected 4 KiB clusters")
    bits = volume_bitmap(fs, len(first))
    reads = [first] + [read_again(paths[0], path, first, bits) for path in paths[1:]]
    hashes = [sha(r) for r in reads]
    if len(set(hashes)) == 2:
        raise ValueError("A duplicated whole image cannot break a disagreement")
    source, diffs = combine(reads, bits)
    return source, {
        "acquisitions": hashes,
        "sectors": diffs,
        "identical": len(set(hashes)) == 1,
    }


def mark(rows, log):
    table = {entry["offset"]: entry for entry in log["sectors"]}
    for row in rows:
        changes = []
        pos = 0
        for start, n in row["extents"]:
            for j in range(0, n, STEP):
                if start + j in table:
                    changes.append(dict(file_offset=pos + j, **table[start + j]))
            pos += n
        if changes:
            row.update(
                consensus_sectors=changes,
                warning=True,
                prior_reason=row["reason"],
                reason="read_disagreement",
            )
