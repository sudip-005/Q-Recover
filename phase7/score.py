"""Post-run verification. Reference files must never be mounted during blind recovery."""

import argparse
import itertools
import json
import re
from collections import Counter
from pathlib import Path

import numpy as np

from baseline.carve import continuity
from benchmark.pilot import digest, save
from benchmark.score import photorec, verify_copy
from benchmark.volume import BLOCK, allocated, bitmap
from phase4.data import labels
from phase4.scoring import ranking
from phase6.catalog import make_index

from .fixtures import items, verified


def obstacle(record, target, graph):
    if not record:
        return "retrieval_header"
    y, count = labels(graph, [target])
    if count["miss_join"] or count["miss_end"]:
        return "retrieval_actions"
    log = record["beam"]
    if log["cut"]:
        return "search_budget"
    if log["ambiguous"] or log["decision"] not in ("no_valid_path", "accepted"):
        return "acceptance_guard"
    rank = ranking(graph, y, graph["values"])
    if rank["top1"] < rank["joins"] or rank["end_errors"]:
        return "scoring_rank"
    return "search_unresolved"


def truth_for(keys, photos, entry):
    truth = {}
    for p, t in zip(photos, entry["targets"], strict=True):
        key = t.get("ref", p["sha256"])
        data = verified(keys / (key + ".jpg"), key)
        h = t["clusters"][0] * BLOCK
        if h in truth or len(t["clusters"]) != (len(data) + BLOCK - 1) // BLOCK:
            raise ValueError("Invalid physical map")
        truth[h] = data, t
    return truth


def check_damage(raw, bits, truth, case):
    for ref, t in truth.values():
        changed = []
        errors = 0
        for i, cluster in enumerate(t["clusters"]):
            data = ref[i * BLOCK : (i + 1) * BLOCK]
            observed = raw[cluster * BLOCK : cluster * BLOCK + len(data)]
            if len(observed) != len(data):
                raise ValueError("Target outside image")
            if allocated(bits, cluster) or observed != data:
                changed.append(i)
                if case in ("single", "copies"):
                    errors += sum(
                        (a ^ b).bit_count() for a, b in zip(data, observed, strict=True)
                    )
        if changed != sorted(t["damaged"]):
            raise ValueError("Mismatch between labels and surviving clusters")
        if case in ("single", "copies") and errors != int(bool(changed)):
            raise ValueError("Unexpected bit count")


def source_checks(raw, record, data, bits, used, occupied):
    verify_copy(raw, record, data)
    segments = set()
    for a, n in record["extents"]:
        segments.update(range(a // BLOCK, (a + n - 1) // BLOCK + 1))
    invalid = bool(segments & used) or any(allocated(bits, i) for i in segments)
    occupied.update(segments)
    return invalid


def embedded_previews(root, raw, truth, names):
    """Record thumbnail sidecars with all possible byte matches, never infer their origin."""
    audit = []
    for name in names:
        match = re.fullmatch(r"t([0-9]+)\.jpg", name)
        path = root / name
        if not match or not path.is_file() or path.is_symlink():
            raise ValueError("Unknown PhotoRec sidecar")
        parent = int(match.group(1)) * 512
        data = path.read_bytes()
        ref, _ = truth.get(parent, (b"", None))
        if not data or ref.find(data) <= 0 or data not in raw:
            raise ValueError("Unverified embedded preview")
        matches = []
        start = raw.find(data)
        while start >= 0:
            matches.append(start)
            start = raw.find(data, start + 1)
        audit.append(
            {
                "name": name,
                "parent_header": parent,
                "bytes": len(data),
                "sha256": digest(data),
                "possible_offsets": matches,
                "original_offset": ref.index(data),
            }
        )
    return audit


def verify_files(root, raw, bits, rows, truth, tool, previews=()):
    seen = set()
    used = set()
    names = set()
    exact = set()
    counts = Counter()
    outcomes = []
    for r in rows:
        h = r["header"]
        status = r["status"]
        if tool != "photorec" and h in seen:
            raise ValueError("Two decisions at one header")
        seen.add(h)
        ref, t = truth.get(h, (None, None))
        item = {
            "header": h,
            "status": status,
            "target": ref is not None,
            "damaged": bool(t and t["damaged"]),
        }
        outcomes.append(item)
        if status == "rejected":
            if "name" in r or r["extents"] or "parts" in r:
                raise ValueError("Rejected export")
            counts["rejected"] += 1
            continue
        if status not in ("review", "complete", "partial"):
            raise ValueError("Unknown state")
        if "parts" in r and (
            status != "partial" or tool != "index" or not r["parts"] or "name" in r
        ):
            raise ValueError("Unexpected salvage")
        # Two retained pieces may use disjoint sectors of one cluster.
        # Other files cannot claim any cluster belonging to this file.
        occupied = set()
        spans = []
        end = 0
        for part in r.get("parts", [r]):
            spans.extend((a, a + n) for a, n in part["extents"])
            name = part["name"]
            path = root / name
            if (
                name in names
                or path.is_symlink()
                or not path.resolve().is_relative_to(root.resolve())
            ):
                raise ValueError("Unexpected file")
            names.add(name)
            data = path.read_bytes()
            if (
                not data
                or len(data) != part.get("bytes", len(data))
                or ("sha256" in part and digest(data) != part["sha256"])
            ):
                raise ValueError("Export changed")
            if source_checks(
                raw,
                dict(part, header=part["extents"][0][0] if "parts" in r else h),
                data,
                bits,
                used,
                occupied,
            ):
                counts["allocation_or_reuse"] += 1
                if tool in ("index", "repeat", "review"):
                    raise ValueError("Invalid allocation")
            if status == "partial":
                pos = part.get("file_offset", 0)
                if pos < end:
                    raise ValueError("Overlapping logical ranges")
                end = pos + len(data)
                correct = (
                    ref is not None and pos >= 0 and ref[pos : pos + len(data)] == data
                )
                counts["bad_parts"] += int(not correct)
                counts["parts"] += 1
                counts["verified_partial_bytes"] += len(data) * correct
                if "parts" in r:
                    counts["salvaged_bytes"] += len(data) * correct
                item.setdefault("parts_correct", []).append(correct)
            else:
                equal = ref == data and h not in exact and not t["damaged"]
                if status == "complete" and tool in ("review", "repeat"):
                    raise ValueError("Blind acceptance")
                if tool == "index" and status != "complete":
                    raise ValueError("Indexed review")
                counts["full"] += 1
                if status == "review":
                    counts["withheld"] += 1
                if equal:
                    exact.add(h)
                else:
                    counts["wrong"] += 1
                    counts["wrong_damaged"] += item["damaged"]
                    counts["wrong_foreign"] += ref is None
                item["exact"] = equal
                warning = bool(r.get("warning"))
                item["warning"] = warning
                if warning:
                    counts["alert_exact" if equal else "alert_wrong"] += 1
                    if "read_conflicts" in r:
                        counts["read_exact" if equal else "read_wrong"] += 1
                    if "copy_conflicts" in r:
                        counts["copy_exact" if equal else "copy_wrong"] += 1
        used.update(occupied)
        spans.sort()
        if any(a < previous for (_, previous), (a, _) in itertools.pairwise(spans)):
            raise ValueError("Overlapping physical ranges")
        if status == "partial":
            counts["partial"] += 1
            if "parts" in r:
                counts["localized"] += 1
                counts["localized_original_bytes"] += len(ref) if ref is not None else 0
    ignore = {"report.json", "report.xml", "index.html", "actions.npz"}
    existing = {str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()}
    if existing - ignore != names | {x["name"] for x in previews}:
        raise ValueError("Unreported export")
    counts.update(
        exact=len(exact),
        targets=len(truth),
        intact=sum(not t["damaged"] for ref, t in truth.values()),
    )
    counts["damaged"] = len(truth) - counts["intact"]
    counts["missed_intact"] = counts["intact"] - len(exact)
    return counts, exact, outcomes


def score(item, folder, tool, control=None):
    group, image, keys, photos, e = item
    raw = verified(image, e["image_sha256"])
    truth = truth_for(keys, photos, e)
    if tool == "review":
        check_damage(raw, bitmap(image), truth, e["case"])
    record = {
        "group": group,
        "volume": image.stem,
        "case": e["case"],
        "tool": tool,
        "size": len(raw),
        "hash": digest(raw),
    }
    timing = json.loads((folder / "timing.json").read_bytes())
    if timing["tool"] != tool:
        raise ValueError("Tool changed")
    record.update(timing)
    record["wrapper_peak_kib"] = record.pop("peak_kib", None)
    if "failure" in timing:
        return record
    previews = []
    if tool == "photorec":
        root = folder / "photorec/pr.1"
        extra = []
        rows = list(photorec(root, sidecars=extra))
        previews = embedded_previews(root, raw, truth, extra)
        record["embedded_previews"] = previews
    else:
        root = folder / ("qrecover" if tool == "baseline" else "files")
        result = json.loads((root / "report.json").read_bytes())
        rows = result["outputs"]
        if result["source_sha256"] != e["image_sha256"]:
            raise ValueError("Wrong image")
        if tool != "baseline":
            expected = (
                digest(make_index([keys / (p["sha256"] + ".jpg") for p in photos]))
                if tool == "index"
                else None
            )
            if (
                result["inventory_sha256"] != expected
                or result["comparison_sha256"] != control
                or result["threshold"] is not None
                or result["beam"]["limit"] != 512
            ):
                raise ValueError("Unexpected policy or reference")
            record["beam_peak_kib"] = result["beam"]["peak_kib"]
            record["beam_seconds"] = result["beam"]["seconds"]
            record["actions_sha256"] = digest((root / "actions.npz").read_bytes())
    counts, exact, outcomes = verify_files(
        root, raw, bitmap(image), rows, truth, tool, previews
    )
    if previews:
        counts["extra_previews"] = len(previews)
    if tool == "review":
        with np.load(root / "actions.npz", allow_pickle=False) as f:
            graph = dict(f)
        by_header = {r["header"]: r for r in rows}
        y, stats = labels(graph, e["targets"])
        ranks = ranking(graph, y, graph["values"])
        counts.update(
            eligible_joins=stats["joins"],
            available_joins=stats["available"],
            top1=ranks["top1"],
        )
        obstacles = {}
        for h, (reference, target) in truth.items():
            if h not in exact and not target["damaged"]:
                reason = obstacle(by_header.get(h), target, graph)
                # Secondary check only. Preserve the original graph/log category.
                if continuity(reference)[0] != len(reference):
                    counts["strict_reference_rejected"] += 1
                    record.setdefault("strict_reference_rejected", []).append(h)
                obstacles[h] = reason
                counts[reason] += 1
        record["obstacles"] = obstacles
    if tool != "photorec" and tool != "baseline":
        record["report"] = result
    else:
        record["outputs"] = rows
    record.update(counts=dict(counts), outcomes=outcomes)
    return record


def collect(root, seal, blind, aided, out):
    batch = list(items(root, seal))
    controls = {
        g: e["image_sha256"] for g, _, _, _, e in batch if e["case"] == "variable"
    }
    out.mkdir(parents=True, mode=0o700, exist_ok=False)
    for item in batch:
        group, path, _, _, entry = item
        case = entry["case"]
        engines = ["review"]
        if case != "copies":
            engines += ["baseline", "photorec"]
        if case in ("single", "variable"):
            engines += ["index"]
        if case == "single":
            engines += ["repeat"]
        for tool in engines:
            base = aided if tool in ("index", "repeat") else blind
            folder = base / path.stem / tool
            row = score(
                item, folder, tool, controls[group] if tool == "repeat" else None
            )
            save(out / (path.stem + "-" + tool + ".json"), row)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("root", "seal", "blind", "aided", "out"):
        p.add_argument(key, type=Path)
    collect(**vars(p.parse_args()))
