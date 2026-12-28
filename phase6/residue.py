"""Look for conflicting fragments even when no second JPEG header survives."""

from collections import defaultdict

from baseline.carve import scan_offset
from benchmark.volume import BLOCK, allocated

from .catalog import STEP


def inspect(rows, folder, raw, bits):
    """Require an exact neighboring scan sector and a one-bit disagreement.

    Compare separate physical clusters at the same within-cluster offset.
    Two half-sector anchors retrieve pairs even when the last bit changed.
    A conflict is symmetric evidence, never a correction.
    """
    anchors = defaultdict(list)
    half = STEP // 2
    entries = 0
    for row in rows:
        if row["status"] != "review":
            continue
        data = (folder / row["name"]).read_bytes()
        start = scan_offset(data)
        if start is None:
            continue
        cursor = 0
        for a, n in row["extents"]:
            for j in range(0, n, STEP):
                pos = a + j
                slot = pos % BLOCK
                logical = cursor + j
                if logical < start or logical + STEP > len(data) - 2:
                    continue
                adjacent = []
                if slot >= STEP and logical - STEP >= start:
                    adjacent.append(-STEP)
                if slot + 2 * STEP <= BLOCK and logical + 2 * STEP <= len(data) - 2:
                    adjacent.append(STEP)
                for delta in adjacent:
                    other = raw[pos + delta : pos + delta + STEP]
                    if len(set(other)) < 64:
                        continue
                    for off in (0, half):
                        k = slot, delta, off, other, raw[pos + off : pos + off + half]
                        entries += 1
                        if entries > 65536:
                            return "limited"
                        anchors[k].append((row, pos, logical))
            cursor += n
    if not anchors:
        return
    probes = 0
    for b in range(len(raw) // BLOCK):
        if allocated(bits, b) or raw[b * BLOCK : (b + 1) * BLOCK] == bytes(BLOCK):
            continue
        for slot in range(0, BLOCK, STEP):
            pos = b * BLOCK + slot
            for delta in (-STEP, STEP):
                if not 0 <= slot + delta < BLOCK:
                    continue
                neighbor = raw[pos + delta : pos + delta + STEP]
                if not any(neighbor):
                    continue
                for off in (0, half):
                    k = slot, delta, off, neighbor, raw[pos + off : pos + off + half]
                    for row, src, logical in anchors.get(k, ()):
                        probes += 1
                        if probes > 100000:
                            return "limited"
                        if pos == src or "residue_conflict" in row:
                            continue
                        first = raw[src : src + STEP]
                        peer = raw[pos : pos + STEP]
                        if (
                            int.from_bytes(first, "big") ^ int.from_bytes(peer, "big")
                        ).bit_count() != 1:
                            continue
                        i = next(i for i in range(STEP) if first[i] != peer[i])
                        row["residue_conflict"] = {
                            "file_offset": logical + i,
                            "source_offset": src + i,
                            "other_offset": pos + i,
                            "neighbor_delta": delta,
                        }
                        row.update(warning=True, reason="residue_conflict")
    return "checked"
