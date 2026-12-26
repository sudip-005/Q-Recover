"""Check method pairing, reference use and outcomes before publishing counts."""

from collections import Counter, defaultdict

from benchmark.layouts import CASES as FLOWERS
from benchmark.robust import CASES as CALTECH


def verify_outcomes(r):
    """Recompute candidate and range counts from the individual decisions."""
    tool = r["tool"]
    counts = r["counts"]
    if any(type(n) is not int or n < 0 for n in counts.values()):
        raise ValueError("Invalid metric")
    if tool in ("index", "review", "repeat"):
        report = r["report"]
        if (
            report["source_sha256"] != r["hash"]
            or report["reference_mode"] != ("blocks" if tool == "index" else "none")
            or bool(report["inventory_sha256"]) != (tool == "index")
            or bool(report["comparison_sha256"]) != (tool == "repeat")
            or report["threshold"] is not None
        ):
            raise ValueError("Reference or threshold changed")
        outputs = report["outputs"]
    else:
        outputs = r["outputs"]
    observed = Counter()
    if len(outputs) != len(r["outcomes"]):
        raise ValueError("Incomplete decision list")
    for record, result in zip(outputs, r["outcomes"], strict=True):
        status = record["status"]
        if (
            record["header"] != result["header"]
            or status != result["status"]
            or (status == "complete" and tool in ("review", "repeat"))
            or (status == "review" and tool not in ("review", "repeat"))
        ):
            raise ValueError("Inconsistent reader decision")
        if status in ("complete", "review"):
            if type(result.get("exact")) is not bool or result.get(
                "warning"
            ) != record.get("warning", False):
                raise ValueError("Missing candidate assessment")
            if result["exact"] and (result["damaged"] or not result["target"]):
                raise ValueError("Impossible exact outcome")
            kind = "exact" if result["exact"] else "wrong"
            observed[kind] += 1
            observed["full"] += 1
            observed["withheld"] += status == "review"
            observed["alert_" + kind] += result["warning"]
            if kind == "wrong":
                observed["wrong_damaged"] += result["damaged"]
                observed["wrong_foreign"] += not result["target"]
        elif status == "partial":
            observed["partial"] += 1
            parts = record.get("parts", [record])
            if len(parts) != len(result["parts_correct"]):
                raise ValueError("Unpaired partial ranges")
            for part, ok in zip(parts, result["parts_correct"], strict=True):
                observed["parts"] += 1
                observed["bad_parts"] += not ok
                n = sum(n for _, n in part["extents"])
                observed["verified_partial_bytes"] += n * ok
                if "parts" in record:
                    observed["salvaged_bytes"] += n * ok
        elif status == "rejected":
            observed["rejected"] += 1
        else:
            raise ValueError("Unknown decision")
    metrics = (
        "exact",
        "wrong",
        "wrong_damaged",
        "wrong_foreign",
        "alert_exact",
        "alert_wrong",
        "full",
        "withheld",
        "partial",
        "parts",
        "bad_parts",
        "verified_partial_bytes",
        "salvaged_bytes",
        "rejected",
    )
    if any(observed[k] != counts.get(k, 0) for k in metrics):
        raise ValueError("Reported totals disagree with outcomes")


def audit(trials, seal):
    volumes = defaultdict(dict)
    groups = defaultdict(list)
    followup = Counter()
    for r in trials:
        key = r["volume"]
        if r["hash"] != seal["images"].get(key + ".img") or r["tool"] in volumes[key]:
            raise ValueError("Changed or repeated observation")
        volumes[key][r["tool"]] = r
    if len(volumes) != len(seal["images"]) or len(volumes) != 99:
        raise ValueError("Expected one bundle per sealed input")
    controls = {
        b["review"]["group"]: b["review"]["hash"]
        for b in volumes.values()
        if "review" in b and b["review"]["case"] == "variable"
    }
    for bundle in volumes.values():
        if "review" not in bundle:
            raise ValueError("Missing review")
        blind = bundle["review"]
        case = blind["case"]
        group = blind["group"]
        groups[group].append(case)
        required = {"review"}
        if case != "copies":
            required.update(("baseline", "photorec"))
        if case in ("variable", "single"):
            required.add("index")
        if case == "single":
            required.add("repeat")
        if set(bundle) != required:
            raise ValueError("Unexpected tool set")
        for r in bundle.values():
            verify_outcomes(r)
            c = r["counts"]
            if (
                r["group"] != group
                or r["case"] != case
                or c["intact"] + c["damaged"] != c["targets"]
                or c["intact"] != blind["counts"]["intact"]
                or c["targets"] != blind["counts"]["targets"]
                or c["exact"] + c.get("wrong", 0) != c.get("full", 0)
            ):
                raise ValueError("Outcome denominator mismatch")
            if r["tool"] == "review" and len(r["obstacles"]) != c["missed_intact"]:
                raise ValueError("Unaccounted miss")
        if case == "single":
            reread = bundle["repeat"]
            if reread["report"]["comparison_sha256"] != controls.get(group):
                raise ValueError("Unpaired acquisition")

            def decisions(record):
                return [
                    (o["header"], o["status"], o.get("sha256"), o["extents"])
                    for o in record["report"]["outputs"]
                ]

            if decisions(reread) != decisions(blind):
                raise ValueError("Comparison changed a blind placement")
        if "index" in bundle:
            indexed = {r["header"]: r for r in bundle["index"]["report"]["outputs"]}
            for o in blind["outcomes"]:
                if o.get("exact") is False:
                    followup["incorrect_full"] += 1
                    outcome = indexed[o["header"]]
                    followup[outcome["reason"]] += 1
            if bundle["index"]["counts"].get("wrong") or bundle["index"]["counts"].get(
                "bad_parts"
            ):
                raise ValueError("Independent verification failed")
    if Counter(g.split("-")[0] for g in groups) != {
        "flowers": 3,
        "caltech": 2,
        "pets": 8,
        "imagenette": 8,
    }:
        raise ValueError("Unexpected source mix")
    for g, cases in groups.items():
        source = g.split("-")[0]
        expected = {"flowers": FLOWERS, "caltech": CALTECH}.get(
            source,
            (
                "variable",
                "single",
                "copies",
                "444" if int(g.split("-")[1]) % 20 == 0 else "restart",
            ),
        )
        if sorted(cases) != sorted(expected):
            raise ValueError("Scenario coverage changed")
    return dict(followup)
