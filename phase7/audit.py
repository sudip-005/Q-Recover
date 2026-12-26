"""Check method pairing, reference use and outcomes before publishing counts."""

from collections import Counter, defaultdict

from benchmark.layouts import CASES as FLOWERS
from benchmark.robust import CASES as CALTECH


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
    for bundle in volumes.values():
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
