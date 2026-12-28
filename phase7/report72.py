"""Check the sealed observations and re-create aggregate transfer results."""

import argparse
import json
import random
from collections import Counter, defaultdict
from pathlib import Path

from benchmark.pilot import save

from .check import inventory
from .transfer import SEED, STRATA

BASE = ("intact-review", "intact-deep", "single-review", "single-deep")
ARMS = (*BASE, "three-reads", "with-residue")


def checked(obs):
    """Recompute counts from candidate labels. Raw bytes are checked at scoring."""
    report = obs["report"]
    arm = obs["arm"]
    outputs = report["outputs"]
    outcomes = obs["outcomes"]
    if (
        report["inventory_sha256"] is not None
        or report["threshold"] is not None
        or report["counts"]["complete"]
        or report["comparison_sha256"] is not None
        or report["deep"] != (not arm.endswith("-review"))
        or bool(report["consensus"]) != (arm == "three-reads")
    ):
        raise ValueError("Unexpected approval or input")
    c = Counter(
        targets=8,
        full=0,
        wrong=0,
        wrong_damaged=0,
        wrong_foreign=0,
        alert_exact=0,
        alert_wrong=0,
        withheld=0,
        partial=0,
        bad_parts=0,
        intact=0,
        damaged=0,
    )
    damaged = arm.startswith("single") or arm == "with-residue"
    c["damaged" if damaged else "intact"] = 8
    headers = set()
    exact = set()
    for row, item in zip(outputs, outcomes, strict=True):
        h = row["header"]
        if (
            h != item["header"]
            or h in headers
            or row["status"] != item["status"]
            or item["damaged"] != (damaged and item["target"])
        ):
            raise ValueError("Unpaired outcome")
        headers.add(h)
        status = row["status"]
        if status == "review":
            if item["exact"] and (item["damaged"] or not item["target"]):
                raise ValueError("Invalid exact result")
            if item["warning"] != bool(row.get("warning")):
                raise ValueError("Changed alert")
            c["full"] += 1
            c["withheld"] += 1
            if item["exact"]:
                exact.add(h)
            else:
                c["wrong"] += 1
                c["wrong_foreign"] += not item["target"]
                c["wrong_damaged"] += item["damaged"]
            if item["warning"]:
                c["alert_exact" if item["exact"] else "alert_wrong"] += 1
                c["copy_exact" if item["exact"] else "copy_wrong"] += (
                    "copy_conflicts" in row
                )
            c["residue_conflicts"] += "residue_conflict" in row
            c["metadata_retry"] += row.get("retry", {}).get("paths") == 1
        elif status == "partial":
            if item.get("parts_correct") != [True]:
                raise ValueError("Incorrect or unscored partial")
            c["parts"] += 1
            c["partial"] += 1
            c["verified_partial_bytes"] += row["bytes"]
        elif status == "rejected":
            c["rejected"] += 1
        else:
            raise ValueError("Unexpected output status")
    c["exact"] = len(exact)
    c["missed_intact"] = c["intact"] - len(exact)
    if (
        c != Counter(obs["counts"])
        or c["alert_exact"] + c["alert_wrong"] != report["warnings"]
    ):
        raise ValueError("Counts disagree with observations")
    c["quiet_wrong"] = c["wrong"] - c["alert_wrong"]
    c["automatic_acceptances"] = 0
    return c, exact


def interval(by_source):
    """Stratified paired bootstrap with each whole volume as a unit."""
    rng = random.Random(SEED)
    denominator = 8 * sum(len(v) for v in by_source.values())

    def sample():
        return sum(sum(rng.choices(v, k=len(v))) for v in by_source.values())

    values = sorted(sample() / denominator for _ in range(10000))
    return [values[249], values[9749]]


def content_counts(report, originals):
    """Origin damage and recovered byte equality are separate questions.

    A physically distinct surviving cluster can reconstruct a damaged target.
    Never count an embedded preview or another target at a different header.
    """
    if len(originals) != 8 or len(set(originals.values())) != 8:
        raise ValueError("Missing or duplicated originals")
    c = Counter(
        content_exact=0, content_wrong=0, alert_content_exact=0, alert_content_wrong=0
    )
    for r in report["outputs"]:
        if r["status"] != "review":
            continue
        if not r.get("sha256"):
            raise ValueError("Missing export digest")
        same = originals.get(str(r["header"])) == r["sha256"]
        key = "content_exact" if same else "content_wrong"
        c[key] += 1
        if r.get("warning"):
            c["alert_" + key] += 1
    c["quiet_content_wrong"] = c["content_wrong"] - c["alert_content_wrong"]
    return c


def summary(folder, camera=False):
    arms = BASE if camera else ARMS
    groups = (
        [f"camera-{i}" for i in range(0, 32, 8)]
        if camera
        else [f"{s}-{i}" for s, n, _ in STRATA for i in range(0, n, 8)]
    )
    if {
        p.relative_to(folder).parts[:2] for p in folder.glob("*/*/observation.json")
    } != {(g, a) for g in groups for a in arms}:
        raise ValueError("Incomplete or unexpected observations")
    totals = {a: Counter() for a in arms}
    strata = defaultdict(lambda: {a: Counter() for a in arms})
    differences = defaultdict(list)
    pairs = Counter()
    hashes = set()
    for group in groups:
        src = group.split("-")[0]
        originals = json.loads((folder / group / "references.json").read_bytes())
        reports = {}
        hits = {}
        for arm in arms:
            obs = json.loads((folder / group / arm / "observation.json").read_bytes())
            if (group, arm) != (obs["group"], obs["arm"]):
                raise ValueError("Unpaired trial")
            reports[arm] = obs["report"]
            counts, hits[arm] = checked(obs)
            content = content_counts(reports[arm], originals)
            if arm != "with-residue" and content["content_exact"] != counts["exact"]:
                raise ValueError("Content and placement disagree without residue")
            counts.update(content)
            totals[arm].update(counts)
            strata[src][arm].update(counts)
        for case in ("intact", "single"):
            key = reports[case + "-review"]["source_sha256"]
            if key in hashes or reports[case + "-deep"]["source_sha256"] != key:
                raise ValueError("Repeated or unpaired image")
            hashes.add(key)
        before, after = hits["intact-review"], hits["intact-deep"]
        pairs.update(
            gained=len(after - before),
            lost=len(before - after),
            shared=len(before & after),
        )
        differences[src].append(len(after) - len(before))
        if not camera:
            log = reports["three-reads"]["consensus"]
            if (
                log["acquisitions"][0] != reports["single-review"]["source_sha256"]
                or len(set(log["acquisitions"])) != 3
                or reports["three-reads"]["source_sha256"]
                != reports["intact-review"]["source_sha256"]
                or log["source"] != reports["three-reads"]["source_sha256"]
                or hits["three-reads"] != after
            ):
                raise ValueError("Unpaired three-read trial")
            totals["three-reads"]["disputed_sectors"] += len(log["sectors"])
    result = {"groups": len(groups), "arms": totals, "paired": pairs}
    if not camera:
        result.update(sources=dict(strata), paired_interval=interval(differences))
    return result


def rebuild(root, out):
    if inventory(root) != json.loads((root / "inventory.json").read_bytes()):
        raise ValueError("Evidence changed")
    result = {
        "transfer": summary(root / "transfer"),
        "replay": summary(root / "camera", True),
    }
    controls = json.loads((root / "common-mode.json").read_bytes())
    groups = {f"{s}-{i}" for s, n, _ in STRATA for i in range(0, n, 8)}
    if len(controls) != len(groups) or {r["group"] for r in controls} != groups:
        raise ValueError("Incomplete common-mode control")
    for r in controls:
        log = r["log"]
        trial = json.loads(
            (
                root / "transfer" / r["group"] / "single-deep/observation.json"
            ).read_bytes()
        )
        if (
            r["source"] != trial["report"]["source_sha256"]
            or r["affected"] != 8
            or log["acquisitions"] != [r["source"]] * 3
            or not log["identical"]
            or log["sectors"]
        ):
            raise ValueError("Invalid common-mode evidence")
    result["persistent_errors"] = {
        "groups": len(controls),
        "unchanged_damaged": sum(r["affected"] for r in controls),
    }
    out.mkdir(parents=True, exist_ok=False)
    save(out / "results.json", result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    rebuild(args.root, args.out)
