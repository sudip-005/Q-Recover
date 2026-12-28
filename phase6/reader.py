"""Review JPEG recovery from one controlled NTFS image, entirely offline."""

import argparse
import io
import json
import re
import time
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from dissect.ntfs import NTFS

from benchmark.score import verify_copy
from benchmark.volume import BLOCK, allocated
from phase4.graph import read_volume
from phase5.evidence import candidates
from phase5.reader import MODELS
from recover import volume_bitmap

from .catalog import MAX_INDEX, Catalog, bounded, salvage, sha
from .corroboration import annotate, annotate_previews, read_again
from .metadata import locate, suspect_clusters
from .model import estimate, matrix
from .observe import observe
from .runtime import MODEL_SHA, load_model
from .screen import screen
from .viewer import render
from .warning import warning_limit

SUFFIX = {"complete": ".jpg", "partial": ".partial", "review": ".candidate"}


def inventory(path):
    blob = bounded(path, MAX_INDEX)
    lines = blob.decode("ascii").splitlines()
    if not lines or any(not re.fullmatch("[0-9a-fA-F]{64}", s) for s in lines):
        raise ValueError("Provide one SHA-256 digest per line, without filenames")
    return {s.lower() for s in lines}, sha(blob)


def check_bytes(raw, bits, record, data, used):
    if not record["extents"] or any(
        type(k) is not int for pair in record["extents"] for k in pair
    ):
        raise ValueError("Missing source extents")
    verify_copy(raw, record, data)
    for start, size in record["extents"]:
        if start % BLOCK:
            raise ValueError("Unaligned extent")
        for i in range(start // BLOCK, (start + size - 1) // BLOCK + 1):
            if i in used or allocated(bits, i):
                raise ValueError("Reused or allocated source block")
            used.add(i)


def decide(record, log, model, known, data):
    """A reference can verify a finished candidate only after all beam checks."""
    h = record["header"]
    row = {
        "header": h,
        "status": record["status"],
        "reason": log["decision"],
        "extents": [],
    }
    if record["status"] == "rejected":
        if data is not None or record["extents"]:
            raise ValueError("Rejected output has data")
        return row
    checksum = sha(data)
    indexed = isinstance(known, Catalog)
    if indexed:
        kind, gaps = known.match(data, partial=record["status"] == "partial")
        row["index_result"] = kind
        if record["status"] == "partial" and kind != "prefix":
            row.update(
                status="rejected",
                reason="unverified_prefix",
                beam_reason=log["decision"],
            )
            return row
    if record["status"] == "complete":
        p = float(estimate(model, matrix([record["evidence"]]))[0])
        row.update(study_estimate=p, evidence=record["evidence"])
        if known is not None:
            if indexed and kind == "localized":
                parts = salvage(data, record["extents"], h, gaps)
                row.update(
                    status="partial",
                    reason="damaged_blocks",
                    parts=parts,
                    gaps=gaps,
                    candidate_sha256=checksum,
                    bytes=sum(p["bytes"] for p in parts),
                )
                return row
            if (indexed and kind != "exact") or (not indexed and checksum not in known):
                row.update(
                    status="rejected",
                    reason="inventory_mismatch",
                    attempted_extents=record["extents"],
                    candidate_sha256=checksum,
                )
                return row
            row.update(reason="inventory_match")
        else:
            row.update(
                status="review",
                reason="no_validated_threshold"
                if model["threshold"] is None
                else "independent_check_required",
            )
    elif record["status"] != "partial":
        raise ValueError("Unexpected recovery status")
    name = f"{row['status']}/{h:012x}" + SUFFIX[row["status"]]
    row.update(name=name, bytes=len(data), sha256=checksum, extents=record["extents"])
    return row


def recover(
    image,
    out,
    known_sha256=None,
    *,
    block_index=None,
    compare_image=None,
    deep=False,
    read_set=None,
    legacy_warnings=False,
):
    if read_set is not None:
        if compare_image is not None:
            raise ValueError("Choose one acquisition mode")
        deep = True
    if deep and (known_sha256 is not None or block_index is not None):
        raise ValueError("Run deep blind review separately from trusted verification")
    start = time.perf_counter()
    model = load_model()
    limit = warning_limit()
    if compare_image is not None and (
        known_sha256 is not None or block_index is not None
    ):
        raise ValueError(
            "Run acquisition comparison separately from trusted verification"
        )
    if known_sha256 is not None and block_index is not None:
        raise ValueError("Use one reference inventory")
    if block_index is not None:
        known = Catalog(bounded(block_index, MAX_INDEX))
        inventory_sha = known.digest
    else:
        known, inventory_sha = inventory(known_sha256) if known_sha256 else (None, None)
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    with TemporaryDirectory(dir=out) as tmp:
        work = Path(tmp)
        folder = work / "raw"
        stage = work / "checked"
        stage.mkdir()
        for kind in SUFFIX:
            (stage / kind).mkdir()
        consensus = None
        if read_set is not None:
            from .consensus import acquire, mark

            paths = [image, *read_set]
            raw, consensus = acquire(paths)
            source = work / "consensus.img"
            consensus["source"] = sha(raw)
            source.write_bytes(raw)
        else:
            source = image
        beam = observe(source, folder, MODELS)
        raw = read_volume(source)
        if consensus is not None and sha(raw) != consensus["source"]:
            raise ValueError("Consensus source changed")
        if sha(raw) != beam["source_sha256"]:
            raise ValueError("Source changed during recovery")
        validated = dict(candidates(beam))
        bits = volume_bitmap(NTFS(io.BytesIO(raw)), len(raw))
        logs = {log["header"]: log for log in beam.pop("search")}
        # Reserve every beam claim in advance, including later headers.
        reserved = {
            i
            for r in beam["outputs"]
            for a, n in r["extents"]
            for i in range(a // BLOCK, (a + n - 1) // BLOCK + 1)
        }
        reserved.update(h // BLOCK for h in logs)
        used = set()
        final_used = set()
        outputs = []
        for r in beam.pop("outputs"):
            h = r["header"]
            log = logs[h]
            payload = None
            if r["status"] != "rejected":
                name = f"{h:012x}" + SUFFIX[r["status"]]
                if r["name"] != name:
                    raise ValueError("Unexpected beam filename")
                payload = (folder / name).read_bytes()
                check_bytes(raw, bits, r, payload, used)
            if r["status"] == "complete" and (
                validated[h]["candidate_bytes"] != len(payload)
                or validated[h]["candidate_runs"] != len(r["extents"])
            ):
                raise ValueError("Candidate disagrees with search evidence")
            row = decide(r, log, model, known, payload)
            if r["status"] == "complete" and row["status"] in ("review", "rejected"):
                suspect = suspect_clusters(payload, r["extents"])
                if suspect:
                    row["suspect_metadata_offsets"] = suspect
                    if isinstance(known, Catalog):
                        replacement = locate(
                            payload, r, suspect, known, raw, bits, reserved
                        )
                        if replacement is not None:
                            extents, payload = replacement
                            row = decide(
                                dict(r, extents=extents), log, model, known, payload
                            )
                            row.update(
                                reason="indexed_metadata",
                                beam_extents=r["extents"],
                                replaced_offsets=suspect,
                            )
                            for a, n in extents:
                                reserved.update(
                                    range(a // BLOCK, (a + n - 1) // BLOCK + 1)
                                )
            if row["status"] == "review":
                visual = screen(payload)
                value = visual["score"]
                row["warning"] = value is not None and value > limit
                row["visual_check"] = visual
                if row["warning"]:
                    row["reason"] = "visual_anomaly"
                if row.get("suspect_metadata_offsets"):
                    row.update(warning=True, reason="metadata_anomaly")
            if "name" in row:
                check_bytes(raw, bits, row, payload, final_used)
            if row.get("parts"):
                # Reserve the original cluster map once. Both retained ranges can
                # occupy different sectors of one physical cluster.
                check_bytes(raw, bits, r, payload, final_used)
            for part in row.get("parts", []):
                a, n = part["file_offset"], part["bytes"]
                data = payload[a : a + n]
                verify_copy(
                    raw,
                    {"header": part["extents"][0][0], "extents": part["extents"]},
                    data,
                )
                with (stage / part["name"]).open("xb") as f:
                    f.write(data)
            row["beam"] = log
            for k in ("other_header", "contested_offset", "metadata_offset"):
                if k in r:
                    row[k] = r[k]
            if "name" in row:
                with (stage / row["name"]).open("xb") as f:
                    f.write(payload)
            outputs.append(row)
        second = (
            None
            if compare_image is None
            else read_again(image, compare_image, raw, bits)
        )
        residue = None
        if deep:
            from .deep import refine
            from .residue import inspect
            from .shift import CUTOFF, shift

            annotate_previews(outputs, raw, bits)
            refine(raw, bits, outputs, stage, limit, check_bytes)
            checked = set()
            for row in outputs:
                row.pop("possible_preview_of", None)
                if "name" in row:
                    data = (stage / row["name"]).read_bytes()
                    if sha(data) != row["sha256"]:
                        raise ValueError("Changed review output")
                    check_bytes(raw, bits, row, data, checked)
                    if row["status"] == "review":
                        row["dc_shift"] = dc = shift(data)
                        if dc and dc["score"] > CUTOFF:
                            row.update(warning=True, reason="dc_shift")
            residue = inspect(outputs, stage, raw, bits)
            if consensus is not None:
                mark(outputs, consensus)
        if known is None:
            annotate(outputs, stage, raw, second)
        if known is None and not legacy_warnings:
            from .forensics import annotate as assess

            assess(outputs, stage)
        # Separate origin advisory, independent of recovery and confidence.
        annotate_previews(outputs, raw, bits)
        counts = Counter(r["status"] for r in outputs)
        report = {
            "schema": "phase6-review-v2",
            "deep": deep,
            "consensus": consensus,
            "residue_check": residue,
            "comparison_sha256": sha(second) if second is not None else None,
            "warning_cutoff": limit,
            "warnings": sum(r.get("warning", False) for r in outputs),
            "reference_mode": "blocks"
            if block_index
            else "digest"
            if known_sha256
            else "none",
            "source_sha256": beam.pop("source_sha256"),
            "source_bytes": len(raw),
            "beam": beam,
            "estimator_sha256": MODEL_SHA,
            "threshold": model["threshold"],
            "study_base_rate": model["prior"],
            "inventory_sha256": inventory_sha,
            "counts": {s: counts[s] for s in (*SUFFIX, "rejected")},
            "outputs": outputs,
        }
        (folder / "actions.npz").rename(stage / "actions.npz")
        render(report, stage)
        report["elapsed_seconds"] = time.perf_counter() - start
        (stage / "report.json").write_text(
            json.dumps(report, indent=2, allow_nan=False) + "\n"
        )
        reference = block_index if block_index is not None else known_sha256
        if (
            reference is not None
            and sha(bounded(reference, MAX_INDEX)) != inventory_sha
        ):
            raise ValueError("Reference changed before export")
        if consensus is not None:
            if any(
                sha(read_volume(path)) != h
                for path, h in zip(paths, consensus["acquisitions"], strict=True)
            ):
                raise ValueError("Acquisition changed during comparison")
        elif read_volume(image) != raw or (
            second is not None and read_volume(compare_image) != second
        ):
            raise ValueError("Acquisition changed before export")
        for entry in sorted(stage.iterdir(), key=lambda p: p.name == "index.html"):
            entry.rename(out / entry.name)
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("image", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument(
        "--deep",
        action="store_true",
        help="Retry fragmented JPEG metadata and run additional integrity checks",
    )
    p.add_argument(
        "--legacy-warnings",
        action="store_true",
        help="Reproduce the pre-7.3 visual warning study",
    )
    group = p.add_mutually_exclusive_group()
    group.add_argument(
        "--read-set",
        type=Path,
        nargs=2,
        metavar=("SECOND", "THIRD"),
        help="Use two further reads of a stationary volume with deep review",
    )
    group.add_argument(
        "--compare-image",
        type=Path,
        help="Separate acquisition of the same stationary volume",
    )
    group.add_argument(
        "--block-index",
        type=Path,
        help="Trusted original block index generated by phase6.catalog",
    )
    group.add_argument(
        "--known-sha256", type=Path, help="Trusted list of original SHA-256 digests"
    )
    a = p.parse_args()
    print(recover(**vars(a))["counts"])
    print((a.out / "index.html").resolve())
