"""Verify a reviewed JPEG using complementary sectors from two stationary reads."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from baseline.carve import continuity
from phase4.acceptance import invalid_xmp
from phase4.graph import read_volume
from phase6.catalog import MAX_INDEX, Catalog, bounded, clip, sha
from phase6.reader import recover


def choose(first, second, catalog):
    """Preserve the blind placement. Allow only a unique localized catalog match."""
    first, second = bytes(first), bytes(second)
    if len(first) != len(second):
        raise ValueError("Mismatched read lengths")
    result, gaps = catalog.match(first)
    if result == "exact":
        return first, []
    if result != "localized":
        return None
    ((start, size),) = gaps
    candidate = first[:start] + second[start : start + size] + first[start + size :]
    if (
        catalog.match(candidate)[0] != "exact"
        or continuity(candidate)[0] != len(candidate)
        or invalid_xmp(candidate) is not None
    ):
        return None
    return candidate, gaps


def provenance(extents, length, gaps):
    # Catalog.match returns at most one contiguous damaged interval.
    left, size = gaps[0] if gaps else (length, 0)
    ranges = []
    for source, offset, n in (
        (0, 0, left),
        (1, left, size),
        (0, left + size, length - left - size),
    ):
        if not n:
            continue
        for pos, count in clip(extents, offset, n):
            ranges.append(
                {
                    "acquisition": source,
                    "file_offset": offset,
                    "source_offset": pos,
                    "bytes": count,
                }
            )
            offset += count
    return ranges


def replay(reads, ranges):
    result = bytearray()
    for part in ranges:
        source, pos, n = part["acquisition"], part["source_offset"], part["bytes"]
        if (
            source not in (0, 1)
            or pos < 0
            or n <= 0
            or pos + n > len(reads[source])
            or part["file_offset"] != len(result)
        ):
            raise ValueError("Invalid multi-read source map")
        result.extend(reads[source][pos : pos + n])
    return bytes(result)


def reconcile(image, comparison, index, out):
    catalog = Catalog(bounded(index, MAX_INDEX))
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists() or out.is_symlink():
        raise FileExistsError(out)
    with TemporaryDirectory(dir=out.parent) as tmp:
        root = Path(tmp)
        # Normal blind checks enforce non-overlap and free-cluster membership.
        # The index never reaches the search process.
        blind = recover(image, root / "review", compare_image=comparison)
        sources = [blind["source_sha256"], blind["comparison_sha256"]]
        reads = [read_volume(p) for p in (image, comparison)]
        if list(map(sha, reads)) != sources:
            raise ValueError("Acquisition changed after review")
        stage = root / "verified"
        stage.mkdir(mode=0o700)
        report = {
            "schema": "q-recover-two-read-v1",
            "acquisitions": sources,
            "index_sha256": catalog.digest,
            "outputs": [],
        }
        for r in blind["outputs"]:
            h = r["header"]
            row = {
                "header": h,
                "status": "withheld",
                "reason": r["reason"],
                "blind_status": r["status"],
            }
            report["outputs"].append(row)
            if r["status"] != "review":
                continue
            extents = r["extents"]
            first, second = (
                b"".join(raw[a : a + n] for a, n in extents) for raw in reads
            )
            if sha(first) != r["sha256"]:
                raise ValueError("Inconsistent blind evidence")
            selected = choose(first, second, catalog)
            if selected is None:
                row["reason"] = "no_verified_combination"
                continue
            data, gaps = selected
            ranges = provenance(extents, len(data), gaps)
            if replay(reads, ranges) != data or catalog.match(data)[0] != "exact":
                raise ValueError("Unverified reconstruction")
            name = f"{h:012x}.jpg"
            row.update(
                status="complete",
                reason="complementary_reads" if gaps else "first_read_exact",
                name=name,
                sha256=sha(data),
                bytes=len(data),
                sources=ranges,
            )
            with (stage / name).open("xb") as f:
                f.write(data)
        (stage / "report.json").write_text(json.dumps(report, indent=2) + "\n")
        if sha(bounded(index, MAX_INDEX)) != catalog.digest:
            raise ValueError("Reference changed before export")
        if any(
            read_volume(p) != raw
            for p, raw in zip((image, comparison), reads, strict=True)
        ):
            raise ValueError("Acquisition changed before export")
        if out.exists() or out.is_symlink():
            raise FileExistsError(out)
        stage.rename(out)
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("image", "comparison", "index", "out"):
        p.add_argument(key, type=Path)
    args = p.parse_args()
    rows = reconcile(**vars(args))["outputs"]
    print(sum(r["status"] == "complete" for r in rows), "verified files")
