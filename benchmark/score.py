"""Post-run scoring. This module alone needs both answers and exported bytes."""

import argparse
import json
from collections import Counter
from hashlib import sha256
from itertools import pairwise
from pathlib import Path
from xml.etree import ElementTree

from .layouts import verify_map
from .volume import BLOCK, bitmap


def photorec(folder, *, sidecars=None):
    """Clip PhotoRec's cluster-rounded DFXML extents to the actual file length."""
    xml = ElementTree.parse(folder / "report.xml")
    reported = set()
    for obj in xml.findall("fileobject"):
        name = obj.findtext("filename")
        if Path(name).name != name or name in reported:
            raise ValueError("Unexpected PhotoRec name")
        reported.add(name)
        size = int(obj.findtext("filesize"))
        if (
            size <= 0
            or (folder / name).is_symlink()
            or (folder / name).stat().st_size != size
        ):
            raise ValueError("Invalid PhotoRec size or file")
        extents = []
        for run in obj.findall("byte_runs/byte_run"):
            offset = int(run.get("offset"))
            if offset != sum(n for _, n in extents):
                raise ValueError("Discontinuous PhotoRec output")
            extents.append(
                [int(run.get("img_offset")), min(size - offset, int(run.get("len")))]
            )
        if not extents or sum(n for _, n in extents) != size:
            raise ValueError("Missing PhotoRec provenance")
        yield {
            "name": name,
            "header": extents[0][0],
            "status": "complete",
            "extents": extents,
        }
    actual = {p.name for p in folder.iterdir()} - {"report.xml"}
    if reported - actual or (actual != reported and sidecars is None):
        raise ValueError("Unreported PhotoRec output")
    if sidecars is not None:
        sidecars.extend(sorted(actual - reported))


def joins(row, missing):
    """Adjacent logical runs with both ends present, including unreachable suffixes."""
    start = row[0]
    for i in range(1, len(row)):
        if row[i] != row[i - 1] + 1:
            if i not in missing and i - 1 not in missing:
                yield start * BLOCK, row[i] * BLOCK
            start = row[i]


def verify_copy(raw, item, data):
    if not data or not item.get("extents") or type(item.get("header")) is not int:
        raise ValueError("Invalid provenance")
    cursor = 0
    intervals = []
    for pair in item["extents"]:
        if (
            not isinstance(pair, (list, tuple))
            or len(pair) != 2
            or any(type(v) is not int for v in pair)
        ):
            raise ValueError("Invalid source extent")
        offset, count = pair
        intervals.append((offset, offset + count))
        if offset < 0 or count <= 0 or offset + count > len(raw):
            raise ValueError("Out-of-bounds source extent")
        if data[cursor : cursor + count] != raw[offset : offset + count]:
            raise ValueError("Source offset does not reproduce exported bytes")
        cursor += count
    intervals.sort()
    if any(right > start for (_, right), (start, _) in pairwise(intervals)):
        raise ValueError("Overlapping source extents")
    if cursor != len(data) or item["extents"][0][0] != item["header"]:
        raise ValueError("Invalid provenance")


def validate_exports(records, folder):
    headers = set()
    for r in records:
        h = r["header"]
        if type(h) is not int or h < 0 or h in headers:
            raise ValueError("Invalid or duplicate output header")
        headers.add(h)
        if r["status"] == "rejected":
            if r.get("extents") or "name" in r:
                raise ValueError("Rejected export has data")
        elif r["status"] not in ("complete", "partial"):
            raise ValueError("Unknown export status")
        elif Path(r["name"]).name != r["name"] or (folder / r["name"]).is_symlink():
            raise ValueError("Invalid file name")


def score_outputs(raw, folder, records, targets, incomplete):
    records = list(records)
    validate_exports(records, folder)
    damaged = (
        set(targets)
        if incomplete is True
        else set()
        if incomplete is False
        else set(incomplete)
    )
    if not damaged.issubset(targets):
        raise ValueError("Unknown damaged target")
    names = [r["name"] for r in records if r["status"] != "rejected"]
    if len(set(names)) != len(names) or set(names) != {
        p.name for p in folder.iterdir()
    } - {"report.json", "report.xml"}:
        raise ValueError("Mismatched export inventory")
    counts = Counter()
    exact, claims = set(), set()
    for item in records:
        position = item["header"]
        if item["status"] == "rejected":
            counts["rejected"] += 1
            continue
        data = (folder / item["name"]).read_bytes()
        verify_copy(raw, item, data)
        original = targets.get(position)
        if item["status"] == "partial":
            counts["partial"] += 1
            if original is not None and original.startswith(data):
                counts["verified_prefix_bytes"] += len(data)
            continue
        counts["claims"] += 1
        if original is not None:
            claims.add(position)
        if position not in damaged and data == original:
            exact.add(position)
        else:
            counts["wrong"] += 1
    counts.update(exact=len(exact), coverage=len(claims))
    return counts


def ratio(a, b):
    return round(a / b, 6) if b else None


def summarize(c):
    d = {
        key: c[key]
        for key in ("images", "targets", "eligible", "headers", "joins", "in_pool")
    }
    d["surviving_bytes"] = c["surviving_bytes"]
    d["shortlist_recall"] = ratio(c["in_pool"], c["joins"])
    d["retry_pool_hits"] = c["retry_pool_hits"]
    d["retry_pool_recall"] = ratio(c["retry_pool_hits"], c["joins"])
    d["headers_retried"] = c["headers_retried"]
    for engine in ("baseline", "photorec"):
        e = {
            key: c[engine + "_" + key]
            for key in (
                "exact",
                "claims",
                "wrong",
                "partial",
                "verified_prefix_bytes",
                "coverage",
                "rejected",
            )
        }
        e.update(
            exact_rate=ratio(e["exact"], c["eligible"]),
            all_target_rate=ratio(e["exact"], c["targets"]),
            false_complete_rate=ratio(e["wrong"], e["claims"]),
            seconds=round(c[engine + "_seconds"], 3),
            seconds_per_gib=ratio(c[engine + "_seconds"] * 1024**3, c["volume_bytes"]),
            exact_per_minute=ratio(e["exact"] * 60, c[engine + "_seconds"]),
        )
        d[engine] = e
    return d


def evaluate(root, out, split):
    keys = root / "private"
    groups = json.loads((keys / "manifest.json").read_text())["groups"]
    totals = {"all": Counter()}
    expected = set()
    for group in groups:
        if group["split"] != split:
            continue
        photos = []
        for p in group["photos"]:
            data = (keys / (p["sha256"] + ".jpg")).read_bytes()
            if sha256(data).hexdigest() != p["sha256"]:
                raise ValueError("Original mismatch")
            photos.append(data)
        for entry in group["images"]:
            name, case = entry["name"], entry["case"]
            if Path(name).name != name or Path(name).stem in expected:
                raise ValueError("Duplicate or invalid volume")
            expected.add(Path(name).stem)
            dest = out / Path(name).stem
            q = dest / "qrecover"
            pr = dest / "photorec" / "pr.1"
            raw = (root / "inputs" / split / name).read_bytes()
            report = json.loads((q / "report.json").read_text())
            if (
                not sha256(raw).hexdigest()
                == entry["image_sha256"]
                == report["source_sha256"]
            ):
                raise ValueError("Mismatched source")
            if report["block"] != BLOCK:
                raise ValueError("Wrong block size")
            targets = {
                row[0] * BLOCK: data
                for row, data in zip(entry["clusters"], photos, strict=True)
            }
            verify_map(
                entry["clusters"],
                list(map(len, photos)),
                bitmap(root / "inputs" / split / name),
            )
            incomplete = set()
            surviving = 0
            for row, lost, data in zip(
                entry["clusters"], entry["missing"], photos, strict=True
            ):
                changed = []
                for i, c in enumerate(row):
                    block = data[i * BLOCK : (i + 1) * BLOCK]
                    if raw[c * BLOCK : c * BLOCK + len(block)] != block:
                        changed.append(i)
                    else:
                        surviving += len(block)
                if sorted(lost) != changed:
                    raise ValueError("Inconsistent damage labels")
                if changed:
                    incomplete.add(row[0] * BLOCK)
            c = Counter(
                images=1,
                volume_bytes=len(raw),
                surviving_bytes=surviving,
                targets=len(targets),
                eligible=len(targets) - len(incomplete),
            )
            c["headers"] = len(set(targets) & {r["header"] for r in report["outputs"]})
            # Count both precomputed pools over the same true pairs, regardless
            # of which paths actually needed or reached the retry.
            retry_pool = report.get("retry_pool", report["pool"])
            c["headers_retried"] = len(report.get("retried", []))
            for row, missing in zip(entry["clusters"], entry["missing"], strict=True):
                for a, b in joins(row, missing):
                    c["joins"] += 1
                    c["in_pool"] += b in report["pool"].get(str(a), [])
                    c["retry_pool_hits"] += b in retry_pool.get(str(a), [])
            times = json.loads((dest / "timings.json").read_text())
            pr_records = list(photorec(pr))
            (dest / "photorec.json").write_text(json.dumps(pr_records) + "\n")
            for engine, folder, records in (
                ("baseline", q, report["outputs"]),
                ("photorec", pr, pr_records),
            ):
                scores = score_outputs(raw, folder, records, targets, incomplete)
                c.update({engine + "_" + k: v for k, v in scores.items()})
                c[engine + "_seconds"] = times[engine]
            totals.setdefault(case, Counter()).update(c)
            totals["all"].update(c)
    if not expected or expected != {p.name for p in out.iterdir() if p.is_dir()}:
        raise ValueError("Incomplete or mixed benchmark output")
    return {case: summarize(c) for case, c in totals.items()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pilot", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--split", choices=("train", "validation"), default="train")
    args = parser.parse_args()
    print(json.dumps(evaluate(args.pilot, args.output, args.split), indent=2))
