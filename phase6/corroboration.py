"""Surface disagreements between observations. Agreement does not prove integrity."""

import io
from collections import defaultdict

from dissect.ntfs import NTFS

from benchmark.volume import BLOCK
from phase4.graph import read_volume
from recover import volume_bitmap

from .catalog import STEP, sha


def read_again(image, comparison, raw, bits):
    if image.samefile(comparison):
        raise ValueError("Supply a separate acquisition")
    other = read_volume(comparison)
    if len(raw) != len(other) or raw[:STEP] != other[:STEP]:
        raise ValueError("Acquisitions have different lengths or NTFS boot sectors")
    volume = NTFS(io.BytesIO(other))
    if volume.cluster_size != BLOCK or volume_bitmap(volume, len(other)) != bits:
        raise ValueError("Allocation map changed between acquisitions")
    return other


def changed_sectors(raw, other, extents):
    """Compare only exported bytes, including an unaligned end and no slack."""
    differences = []
    cursor = 0
    for start, n in extents:
        for a in range(start, start + n, STEP):
            b = min(start + n, a + STEP)
            if raw[a:b] != other[a:b]:
                differences.append(
                    {
                        "file_offset": cursor + a - start,
                        "source_offset": a,
                        "bytes": b - a,
                    }
                )
        cursor += n
    return differences


def conflicting_copies(blobs):
    """Matching thirds are lookup anchors, never proof of ownership.

    Use three nonoverlapping anchors so a short change crossing a boundary
    still has a matching third. Compare complete content before reporting.
    """
    groups = defaultdict(list)
    pairs = set()
    result = defaultdict(list)
    for h, data in blobs.items():
        n = len(data)
        if n < 3 * STEP:
            continue
        for j in range(3):
            key = (n, j, sha(data[n * j // 3 : n * (j + 1) // 3]))
            for other in groups[key]:
                if (other, h) in pairs:
                    continue
                pairs.add((other, h))
                peer = blobs[other]
                if data == peer:
                    continue
                # A single short burst can cross one sector boundary.
                changed = []
                for i in range(0, n, STEP):
                    if data[i : i + STEP] != peer[i : i + STEP]:
                        changed.append(i)
                        if changed[-1] - changed[0] > STEP:
                            break
                if changed[-1] - changed[0] > STEP:
                    continue
                a, b = changed[0], min(n, changed[-1] + STEP)
                off = [i for i in range(a, b) if data[i] != peer[i]]
                if off[-1] - off[0] >= 16:
                    continue
                for src, dest in ((h, other), (other, h)):
                    result[src].append(
                        {
                            "other_header": dest,
                            "file_offset": off[0],
                            "span": off[-1] - off[0] + 1,
                        }
                    )
            groups[key].append(h)
    return dict(result)


def annotate(rows, folder, raw, comparison):
    files = {
        r["header"]: (folder / r["name"]).read_bytes()
        for r in rows
        if r["status"] == "review"
    }
    conflicts = conflicting_copies(files)
    for row in rows:
        if row["status"] not in {"review", "partial"}:
            continue
        if row["header"] in conflicts:
            row["copy_conflicts"] = conflicts[row["header"]]
            row["prior_reason"] = row["reason"]
            row.update(warning=True, reason="copy_conflict")
        if comparison is None:
            continue
        changed = changed_sectors(raw, comparison, row["extents"])
        if changed:
            row["read_conflicts"] = changed
            row.setdefault("prior_reason", row["reason"])
            row.update(warning=True, reason="read_conflict")


def annotate_previews(rows, raw, bits):
    """Advisory only. Physical containment cannot prove logical ownership."""
    from baseline.carve import MAX_BYTES, header_segments
    from benchmark.volume import allocated
    from phase4.reader import extent_key

    review = {}
    for r in rows:
        if r["status"] not in ("review", "complete"):
            continue
        spans = extent_key(r["extents"])
        if len(spans) == 1:
            review[r["header"]] = spans[0][1]
    for parent in rows:
        h = parent["header"]
        if not any(h < a < h + MAX_BYTES for a in review):
            continue
        for marker, start, end in header_segments(memoryview(raw)[h : h + MAX_BYTES]):
            if not 0xE0 <= marker <= 0xEF:
                continue
            for child, n in review.items():
                if (
                    h + start <= child
                    and child + n <= h + end
                    and not any(
                        allocated(bits, k)
                        for k in range(h // BLOCK, (child + n - 1) // BLOCK + 1)
                    )
                ):
                    row = next(r for r in rows if r["header"] == child)
                    row.setdefault("possible_preview_of", []).append(
                        {
                            "header": h,
                            "marker": f"APP{marker - 0xE0}",
                            "file_offset": child - h,
                        }
                    )
