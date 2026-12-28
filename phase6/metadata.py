"""Check opaque metadata spans, which are skipped by the JPEG pixel decoder."""

from collections import defaultdict

from baseline import carve as jpeg
from benchmark.volume import BLOCK, allocated
from phase4.acceptance import invalid_xmp
from phase4.reader import extent_key

from .catalog import STEP, chunks, sha

PER_BLOCK = BLOCK // STEP


def suspect_clusters(data, extents):
    """Flag unrelated high-entropy runs wholly inside a JPEG application segment."""
    opaque = [
        (a, b)
        for m, a, b in jpeg.header_segments(data)
        if 0xE0 <= m <= 0xEF or m == 0xFE
    ]
    suspects = []
    cursor = 0
    for _, n in extent_key(extents):
        if (
            cursor
            and n % BLOCK == 0
            and any(a <= cursor and cursor + n <= b for a, b in opaque)
        ):
            for i in range(cursor, cursor + n, BLOCK):
                if jpeg.random_residue(data[i : i + BLOCK]):
                    suspects.append(i)
        cursor += n
    return suspects


def locate(data, record, offsets, catalog, raw, bits, reserved):
    """Resolve only uniquely indexed, otherwise unused physical metadata clusters.

    No search over invented bytes. The scan, JPEG length, and all non-suspect
    ranges must already match the same indexed original.
    """
    if not offsets or 0 in offsets:
        return None
    actual = chunks(data)
    missing = {a // STEP + k for a in offsets for k in range(PER_BLOCK)}
    refs = [
        ref
        for ref in catalog.by_size.get(len(data), ())
        if all(
            i in missing or d == actual[i]
            for i, d in enumerate(catalog.entries[ref][1])
        )
    ]
    if len(refs) != 1:
        return None
    reference = refs[0]
    expected = catalog.entries[reference][1]
    wanted = {a: tuple(expected[a // STEP : a // STEP + PER_BLOCK]) for a in offsets}
    by_first = defaultdict(list)
    for a, digests in wanted.items():
        by_first[digests[0]].append(a)
    found = {}
    for idx in range(len(raw) // BLOCK):
        if idx in reserved or allocated(bits, idx):
            continue
        pos = idx * BLOCK
        first = sha(raw[pos : pos + STEP])
        for a in by_first.get(first, ()):
            if tuple(chunks(raw[pos : pos + BLOCK])) == wanted[a]:
                if a in found:
                    return None
                found[a] = pos
    if len(found) != len(wanted) or len(set(found.values())) != len(found):
        return None
    ranges = []
    cursor = 0
    for start, n in record["extents"]:
        for i in range(0, n, BLOCK):
            ranges.append([found.get(cursor + i, start + i), min(BLOCK, n - i)])
        cursor += n
    spans = [list(pair) for pair in extent_key(ranges)]
    if len(spans) > jpeg.MAX_RUNS:
        return None
    candidate = b"".join(raw[a : a + n] for a, n in spans)
    if (
        sha(candidate) != reference
        or catalog.match(candidate)[0] != "exact"
        or jpeg.continuity(candidate)[0] != len(candidate)
        or invalid_xmp(candidate) is not None
    ):
        return None
    return spans, candidate
