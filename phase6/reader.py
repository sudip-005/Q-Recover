"""Review JPEG recovery from one controlled NTFS image, entirely offline."""

import argparse
import hashlib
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
from phase5.reader import MODELS

from .model import accepted, estimate, matrix
from .observe import observe
from .runtime import MODEL_SHA, load_model
from .viewer import render

SUFFIX = {"complete": ".jpg", "partial": ".partial", "review": ".candidate"}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def inventory(path):
    blob = path.read_bytes()
    lines = blob.decode("ascii").splitlines()
    if not lines or any(not re.fullmatch("[0-9a-fA-F]{64}", s) for s in lines):
        raise ValueError("Provide one SHA-256 digest per line, without filenames")
    return {s.lower() for s in lines}, sha(blob)


def check_bytes(raw, bits, record, data, used):
    if not record["extents"]:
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
    if record["status"] == "complete":
        p = float(estimate(model, matrix([record["evidence"]]))[0])
        row.update(study_estimate=p, evidence=record["evidence"])
        if known is not None:
            if checksum not in known:
                row.update(
                    status="rejected",
                    reason="inventory_mismatch",
                    attempted_extents=record["extents"],
                    candidate_sha256=checksum,
                )
                return row
            row.update(reason="inventory_match")
        elif accepted(p, model["threshold"]):
            row.update(reason="threshold_met")
        else:
            row.update(
                status="review",
                reason="no_validated_threshold"
                if model["threshold"] is None
                else "below_threshold",
            )
    elif record["status"] != "partial":
        raise ValueError("Unexpected recovery status")
    name = f"{row['status']}/{h:012x}" + SUFFIX[row["status"]]
    row.update(name=name, bytes=len(data), sha256=checksum, extents=record["extents"])
    return row


def recover(image, out, known_sha256=None):
    start = time.perf_counter()
    model = load_model()
    known, inventory_sha = inventory(known_sha256) if known_sha256 else (None, None)
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    with TemporaryDirectory(dir=out) as tmp:
        work = Path(tmp)
        folder = work / "raw"
        stage = work / "checked"
        stage.mkdir()
        for kind in SUFFIX:
            (stage / kind).mkdir()
        beam = observe(image, folder, MODELS)
        raw = read_volume(image)
        if sha(raw) != beam["source_sha256"]:
            raise ValueError("Source changed during recovery")
        bits = NTFS(io.BytesIO(raw)).mft.get("$Bitmap").open().read()
        logs = {log["header"]: log for log in beam.pop("search")}
        used = set()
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
            row = decide(r, log, model, known, payload)
            row["beam"] = log
            for k in ("other_header", "contested_offset", "metadata_offset"):
                if k in r:
                    row[k] = r[k]
            if "name" in row:
                with (stage / row["name"]).open("xb") as f:
                    f.write(payload)
            outputs.append(row)
        counts = Counter(r["status"] for r in outputs)
        report = {
            "schema": "phase6-review-v1",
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
        for entry in sorted(stage.iterdir(), key=lambda p: p.name == "index.html"):
            entry.rename(out / entry.name)
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("image", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument(
        "--known-sha256", type=Path, help="Trusted list of original SHA-256 digests"
    )
    a = p.parse_args()
    print(recover(**vars(a))["counts"])
    print((a.out / "index.html").resolve())
