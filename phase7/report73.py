"""Rebuild aggregate single-image results from private observations without photos."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from benchmark.pilot import save
from phase6.forensics import CUTOFF, SCALES, strongest
from phase6.protect import SIZE

from .calibrate73 import CALIBRATION, TEST, upper
from .check import inventory
from .fixtures import verified


def read(path):
    return json.loads(path.read_bytes())


def calibration(root):
    scores = read(root / "calibration/scores.json")
    train = scores["train"]
    clean = [r for r in scores["calibration"] if r]
    if (len(train), len(clean)) != (210, 360):
        raise ValueError("Missing controls")
    scales = tuple(upper([r[i]["score"] for r in train], 0.98) for i in range(3))
    values = [strongest(r, scales)["strength"] for r in clean]
    cutoff = upper(values, 0.975)
    if scales != SCALES or cutoff != CUTOFF:
        raise ValueError("Unexpected thresholds")
    return {
        "development": len(train),
        "controls": len(clean),
        "extra_check_alerts": sum(x > cutoff for x in values),
    }


def check_alert(r, field="alert"):
    d = r["detail"]
    if d["supported"] and (
        d["cutoff"] != CUTOFF or d["alert"] != (d["peak"]["strength"] > CUTOFF)
    ):
        raise ValueError("Changed threshold or decision")
    if r[field] != (r["old"] or d["alert"]):
        raise ValueError("Inconsistent warning")


def screens(rows):
    out = {}
    for arm in ("clean", "single"):
        valid = [r[arm] for r in rows if r[arm]["decodes"]]
        for r in valid:
            check_alert(r)
        out[arm] = {
            "inputs": len(rows),
            "invalid": len(rows) - len(valid),
            "decodable": len(valid),
            "unsupported": sum(not r["detail"]["supported"] for r in valid),
            "previous": sum(r["old"] for r in valid),
            "alerts": sum(r["alert"] for r in valid),
            "quiet": sum(not r["alert"] for r in valid),
        }
    out["additional_damaged_alerts_also_on_clean"] = sum(
        r["single"]["alert"] and not r["single"]["old"] and r["clean"]["alert"]
        for r in rows
        if r["single"]["decodes"] and r["clean"]["decodes"]
    )
    return out


def signed(rows):
    results = Counter()
    for row in rows:
        results["targets"] += 1
        results["intact_control"] += row["intact_control"]
        for kind in ("wrong_key", "two_bits", "record_damage"):
            results[kind + "_refused"] += row["refused"][kind]
        proof = row["export"]
        if proof is None:
            continue
        if (
            (proof["original_sha256"] == row["ref"]) != row["exact"]
            or proof["input_sha256"] != row["stored"]
            or proof["header"] != row["header"]
        ):
            raise ValueError("Wrong export provenance")
        if (
            proof["status"] != "verified_repair"
            or proof["record_size"] != SIZE
            or proof["correction"]
            != {
                "original_offset": row["offset"],
                "input_offset": row["offset"] + SIZE,
                "xor_mask": row["mask"],
            }
        ):
            raise ValueError("Wrong repair location")
        results["exported"] += 1
        results["exact"] += row["exact"]
        results["wrong"] += not row["exact"]
    return dict(results)


def fragments(groups, arm):
    counts = Counter(
        targets=0,
        exact=0,
        wrong=0,
        old_on_wrong=0,
        alert_wrong=0,
        alert_exact=0,
        partial=0,
        incorrect_parts=0,
        approved=0,
    )
    for entry in groups:
        refs = entry[arm]["references"]
        counts["targets"] += len(refs)
        seen = set()
        for item in entry[arm]["outcomes"]:
            h = str(item["header"])
            if h in seen or (h in refs) != item["target"]:
                raise ValueError("Duplicate or inconsistent header")
            seen.add(h)
            status = item["status"]
            if status == "partial":
                counts["partial"] += 1
                counts["incorrect_parts"] += item["parts_correct"].count(False)
            elif status == "review":
                correct = item["sha256"] == refs.get(h)
                if correct != item["content_exact"]:
                    raise ValueError("Wrong reference")
                check_alert(item, "warning")
                key = "exact" if correct else "wrong"
                counts[key] += 1
                counts["alert_" + key] += item["warning"]
                counts["old_on_" + key] += item["old"]
            elif status == "rejected":
                counts["rejected"] += 1
            else:
                raise ValueError("Blind approval or unknown decision")
    return dict(counts, quiet_wrong=counts["wrong"] - counts["alert_wrong"])


def retrospective(rows):
    result = {}
    for arm, n in (("intact-deep", 113), ("single-deep", 81)):
        subset = [r for r in rows if r["arm"] == arm]
        if len(subset) != n or len({x["ref"] for x in subset}) != n:
            raise ValueError("Incomplete replay")
        for r in subset:
            check_alert(r)
            if (r["ref"] == r["sha256"]) != (arm == "intact-deep"):
                raise ValueError("Unmatched replay")
        result[arm] = {
            "review": len(subset),
            "previous": sum(r["old"] for r in subset),
            "alerts": sum(r["alert"] for r in subset),
            "quiet": sum(not r["alert"] for r in subset),
        }
    intact = {r["ref"] for r in rows if r["arm"] == "intact-deep" and r["alert"]}
    result["additional_also_on_clean"] = sum(
        r["ref"] in intact and r["alert"] and not r["old"] for r in subset
    )
    result["up_to_64_pixels"] = sum(r["pixels"] <= 64 for r in subset)
    result["max_channel_change_at_most_8"] = sum(r["max_change"] <= 8 for r in subset)
    return result


def counterfactual(rows, replay):
    cases = {r["ref"]: r["sha256"] for r in replay if r["arm"] == "single-deep"}
    for r in rows:
        proof = r["proof"]
        pos = r["offset"]
        expected = pos if pos < proof["record_offset"] else pos + SIZE
        if (
            cases.pop(r["ref"], None) != r["observed"]
            or r["mask"].bit_count() != 1
            or proof["status"] != "verified_repair"
            or proof["correction"]
            != {"original_offset": pos, "input_offset": expected, "xor_mask": r["mask"]}
            or (proof["original_sha256"] == r["ref"]) != r["exact"]
        ):
            raise ValueError("Unmatched diagnostic")
    if cases:
        raise ValueError("Missing diagnostics")
    return {
        "cases": len(rows),
        "exact_if_previously_protected": sum(r["exact"] for r in rows),
    }


def check_group(folder, kind, rows, audits):
    for path in folder.glob("*/timing.json"):
        if "failure" in read(path):
            raise ValueError("Reader failed")
    if kind == "signed":
        report = read(folder / "result/files/report.json")
        audit = audits.pop(folder.name)
        if (
            audit["source"] != report["source_sha256"]
            or audit["rechecked"] != len(report["outputs"])
            or report["outputs"] != [r["export"] for r in rows if r["export"]]
        ):
            raise ValueError("Mismatch in rechecked exports")
    elif kind == "fragmented":
        for arm in ("clean", "single"):
            report = read(folder / arm / "files/report.json")
            obs = rows[arm]
            if (
                not report["deep"]
                or report["reference_mode"] != "none"
                or report["consensus"]
                or report["comparison_sha256"]
                or report["source_sha256"] != obs["source"]
            ):
                raise ValueError("Incorrect reader or source")
            for item, record in zip(obs["outcomes"], report["outputs"], strict=True):
                if (item["header"], item["status"]) != (
                    record["header"],
                    record["status"],
                ):
                    raise ValueError("Changed decision")
                if item["status"] == "review" and (
                    item["sha256"] != record["sha256"]
                    or item["warning"] != record["warning"]
                    or item["old"] != record["forensics"]["prior_warning"]
                    or item["detail"] != record["forensics"]
                ):
                    raise ValueError("Changed deep review")


def summary(data):
    return {
        "screen": screens(data["screen"]),
        "protected": signed(data["signed"]),
        "fragmented": {
            arm: fragments(data["fragmented"], arm) for arm in ("clean", "single")
        },
    }


def rebuild(root, out):
    if inventory(root) != read(root / "inventory.json"):
        raise ValueError("Unexpected or modified evidence")
    groups = json.loads(verified(root / "test.json", TEST))
    verified(root / "calibration.json", CALIBRATION)
    audits = {a["group"]: a for a in read(root / "audit.json")}
    replay = read(root / "replay73.json")
    combined = defaultdict(list)
    expected = set()
    by_source = {}
    for source, photos in groups.items():
        data = defaultdict(list)
        for kind, step, limit in [
            ("screen", 30, 120),
            ("signed", 10, 120),
            ("fragmented", 8, 16),
        ]:
            for i in range(0, min(limit, len(photos)), step):
                tag = f"{kind}-{source}-{i // step:02d}"
                expected.add(tag)
                rows = read(root / "runs" / tag / "scores.json")
                check_group(root / "runs" / tag, kind, rows, audits)
                refs = [p["sha256"] for p in photos[i : i + step]]
                if kind == "fragmented":
                    for arm in ("clean", "single"):
                        if list(rows[arm]["references"].values()) != refs:
                            raise ValueError("Missing fragmented reference")
                    data[kind].append(rows)
                else:
                    if [r["ref"] for r in rows] != refs:
                        raise ValueError("Unpaired images")
                    data[kind].extend(rows)
            combined[kind].extend(data[kind])
        for a, b in zip(data["screen"], data["signed"], strict=True):
            if any(a[k] != b[k] for k in ("ref", "offset", "mask")) or a[
                "mask"
            ] not in {1 << i for i in range(8)}:
                raise ValueError("Unpaired corruption")
        by_source[source] = summary(data)
    names = read(root / "runs.json")
    if audits or len(names) != len(expected) or set(names) != expected:
        raise ValueError("Missing trial")
    totals = summary(combined)
    n = totals["protected"]["exported"]
    if n and not totals["protected"]["wrong"]:
        totals["protected"]["one_sided_95_upper_iid"] = 1 - 0.05 ** (1 / n)
    result = {
        "calibration": calibration(root),
        "test_manifest": TEST,
        "overall": totals,
        "sources": by_source,
        "retrospective": retrospective(replay),
        "post_trial_simulation": counterfactual(
            read(root / "counterfactual.json"), replay
        ),
        "blind_automatic_error_rate": None,
    }
    out.mkdir(parents=True, exist_ok=False)
    save(out / "results.json", result)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    rebuild(**vars(p.parse_args()))
