"""Run each sealed group in isolated readers, then check files against the keys."""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from benchmark.photos import digest
from benchmark.pilot import save
from benchmark.volume import BLOCK, allocated, bitmap

from .fixtures import verified
from .recheck import camera_items
from .run import measure
from .score import check_damage, truth_for, verify_files
from .transfer import SEED, STRATA, perturb


def stale(source, first, clean, folder, bits):
    """Controlled redundancy. Preserve only the affected cluster per file."""
    data = bytearray(first)
    cursor = len(data) // BLOCK - 2
    for target in clean["targets"]:
        modified = [
            i
            for i in target["clusters"]
            if first[i * BLOCK : (i + 1) * BLOCK] != source[i * BLOCK : (i + 1) * BLOCK]
        ]
        if len(modified) != 1:
            raise ValueError("Expected one changed cluster")
        offset = modified[0] * BLOCK
        while cursor > 1 and (
            allocated(bits, cursor)
            or any(data[(cursor - 1) * BLOCK : (cursor + 2) * BLOCK])
        ):
            cursor -= 1
        if cursor <= 1:
            raise ValueError("No free space for residue")
        data[cursor * BLOCK : (cursor + 1) * BLOCK] = source[offset : offset + BLOCK]
        cursor -= 2
    path = folder / "residue.img"
    path.write_bytes(data)
    return path


def trial(
    folder, group, keys, photos, entry, path, arm, mode, other=None, reference=None
):
    dest = folder / arm
    timing = measure(path, keys, dest, mode, other)
    if "failure" in timing:
        raise ValueError(timing["failure"])
    work = dest / "files"
    report = json.loads((work / "report.json").read_bytes())
    ref = reference or path
    source = verified(ref, entry["image_sha256"])
    bits = bitmap(ref)
    truth = truth_for(keys, photos, entry)
    check_damage(source, bits, truth, entry["case"])
    if (
        report["source_sha256"] != digest(source)
        or report["inventory_sha256"] is not None
        or report["comparison_sha256"] is not None
        or report["threshold"] is not None
        or report["deep"] != (mode != "review")
        or bool(report["consensus"]) != (mode == "consensus")
        or report["counts"]["complete"]
    ):
        raise ValueError("Unexpected recovery mode or image")
    if mode == "consensus":
        log = report["consensus"]
        reads = [p.read_bytes() for p in (path, *other)]
        if log["acquisitions"] != list(map(digest, reads)):
            raise ValueError("Acquisition log mismatch")
        diffs = []
        for start in range(0, len(source), 512):
            sectors = [r[start : start + 512] for r in reads]
            if sectors[0] == sectors[1] == sectors[2]:
                if source[start : start + 512] != sectors[0]:
                    raise ValueError("Changed unanimous sector")
                continue
            known = source[start : start + 512]
            matches = [i for i, s in enumerate(sectors) if s == known]
            if not matches or any(
                col.count(x) < 2
                for x, col in zip(known, zip(*sectors, strict=True), strict=True)
            ):
                raise ValueError("No majority for original sector")
            diffs.append(
                {
                    "offset": start,
                    "sources": matches,
                    "changed_bytes": [
                        sum(a != b for a, b in zip(known, s, strict=True))
                        for s in sectors
                    ],
                }
            )
        if diffs != log["sectors"]:
            raise ValueError("Sector provenance mismatch")
    counts, _, outcomes = verify_files(
        work, source, bits, report["outputs"], truth, "review"
    )
    if counts["full"] != counts["withheld"] or counts["bad_parts"]:
        raise ValueError("Unreviewed output or incorrect partial")
    counts["residue_conflicts"] = sum(
        "residue_conflict" in r for r in report["outputs"]
    )
    counts["metadata_retry"] = sum(
        r.get("retry", {}).get("paths") == 1 and r["status"] == "review"
        for r in report["outputs"]
    )
    record = {
        "group": group,
        "arm": arm,
        "counts": dict(counts),
        "outcomes": outcomes,
        "timing": timing,
        "report": report,
    }
    save(dest / "observation.json", record)
    if arm == "intact-review":
        save(
            folder / "references.json",
            {str(h): digest(data) for h, (data, _) in truth.items()},
        )


def group_run(job):
    name, g, root, out = job
    dest = out / name
    keys = root / "private"
    inputs = root / "inputs" / name
    clean, one, *rest = g["images"]
    photos = g["photos"]
    first = inputs / one["name"]
    intact = inputs / clean["name"]
    raw = verified(intact, clean["image_sha256"])
    damaged = verified(first, one["image_sha256"])
    with TemporaryDirectory(dir=out) as tmp:
        folder = Path(tmp)
        paths = []
        for j, e in enumerate(rest, 1):
            data, actual = perturb(raw, clean, photos, keys, f"{SEED}/{name}/read{j}")
            if actual != e:
                raise ValueError("Acquisition differs from seal")
            check_damage(data, bitmap(intact), truth_for(keys, photos, e), "single")
            path = folder / e["name"]
            path.write_bytes(data)
            paths.append(path)
        for entry, path, case in [(clean, intact, "intact"), (one, first, "single")]:
            for mode in ("review", "deep"):
                trial(dest, name, keys, photos, entry, path, case + "-" + mode, mode)
        trial(
            dest,
            name,
            keys,
            photos,
            clean,
            first,
            "three-reads",
            "consensus",
            paths,
            intact,
        )
        residue = stale(raw, damaged, clean, folder, bitmap(intact))
        trial(
            dest,
            name,
            keys,
            photos,
            dict(one, image_sha256=digest(residue.read_bytes())),
            residue,
            "with-residue",
            "deep",
        )


def run(root, out, jobs, camera=False):
    out.mkdir(exist_ok=False, mode=0o700, parents=True)
    if camera:
        for name, image, keys, photos, entry in camera_items(root):
            kind = "intact" if entry["case"] == "variable" else "single"
            for mode in ("review", "deep"):
                trial(
                    out / name,
                    name,
                    keys,
                    photos,
                    entry,
                    image,
                    kind + "-" + mode,
                    mode,
                )
        return
    seal = json.loads((root / "seal.json").read_bytes())
    groups = json.loads(verified(root / "private/groups.json", seal["manifest"]))
    if (
        set(groups) != {f"{s}-{i}" for s, n, _ in STRATA for i in range(0, n, 8)}
        or seal["photos"] != 128
        or seal["excluded"] != 3032
    ):
        raise ValueError("Changed sampling plan")
    with ProcessPoolExecutor(jobs) as pool:
        list(pool.map(group_run, [(name, g, root, out) for name, g in groups.items()]))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--jobs", type=int, default=1)
    p.add_argument("--camera", action="store_true")
    run(**vars(p.parse_args()))
