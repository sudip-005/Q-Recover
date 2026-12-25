"""Compare the frozen Phase 5 trial with the guarded replay and confirmation."""

import argparse
import json
from pathlib import Path

from benchmark.photos import digest

from .fixtures import CASES, cohort
from .reader import label
from .report import aggregate, load, write

BEAM = ("calls", "beam", 42)


def confirmation(path, seal, inputs):
    index = json.loads((path / "index.json").read_text())
    expected = []
    for group, image, _, _, entry in cohort(inputs, seal, confirmation=True):
        if digest(image.read_bytes()) != entry["image_sha256"]:
            raise ValueError("Confirmation image changed")
        expected.append([group, entry["case"], image.stem])
    if index != expected or len({row[2] for row in index}) != len(index):
        raise ValueError("Unexpected confirmation schedule")
    rows = []
    for group, case, volume in index:
        row = json.loads((path / (volume + ".json")).read_text())[label(BEAM)]
        if (row["group"], row["case"], row["volume"]) != (group, case, volume) or row[
            "counts"
        ]["targets"] != 10:
            raise ValueError("Unpaired confirmation")
        if row.get("policy") != "beam-512-v1" or row["counts"]["wrong"] != len(
            row["wrong"]
        ):
            raise ValueError("Unverified confirmation result")
        rows.append(row)
    return rows


def audit(before, replay, fresh, inputs, out, *, replica=False):
    original = load(before, 144)
    revised = load(replay, 144)
    seal = Path(__file__).resolve().parents[1] / "results/phase51/confirmation.json"
    if replica:
        seal = inputs / "seal.json"
    new = confirmation(fresh, seal, inputs)
    if {r["graph"] for r in revised[BEAM]} & {r["graph"] for r in new}:
        raise ValueError("Repeated evaluation graph")
    comparison = []
    for config, batch in revised.items():
        old = {r["volume"]: r for r in original[config]}
        lost = gained = 0
        wrong_fixed = 0
        for r in batch:
            ref = old[r["volume"]]
            if any(r[k] != ref[k] for k in ("graph", "scores", "case", "group")):
                raise ValueError("Changed graph or model scores")
            for item in (r, ref):
                c = item["counts"]
                if c["wrong"] != len(item["wrong"]) or c["intact"] + c["damaged"] != 10:
                    raise ValueError("Invalid paired counts")
            lost += len(set(r["misses"]) - set(ref["misses"]))
            gained += len(set(ref["misses"]) - set(r["misses"]))
            wrong_fixed += len(set(ref["wrong"]) - set(r["wrong"]))
        stats = aggregate(batch)
        prior = aggregate(original[config])
        if stats["exact"] != prior["exact"] - lost + gained:
            raise ValueError("Inconsistent paired totals")
        comparison.append(
            {
                "run": label(config),
                "old_exact": prior["exact"],
                "exact": stats["exact"],
                "lost": lost,
                "gained": gained,
                "old_wrong": prior["wrong"],
                "wrong": stats["wrong"],
                "wrong_removed": wrong_fixed,
                "impure_partial": stats["impure_partial"],
            }
        )
    rows = []
    for collection, batch in (("replay", revised[BEAM]), ("confirmation", new)):
        for case in ("all", *CASES):
            stats = aggregate([r for r in batch if case == "all" or r["case"] == case])
            rows.append(
                {
                    "cohort": collection,
                    "case": case,
                    **{
                        k: stats[k]
                        for k in (
                            "intact",
                            "damaged",
                            "exact",
                            "wrong",
                            "partial",
                            "impure_partial",
                            "no_export",
                            "exact_rate",
                            "all_rate",
                            "verified_prefix_bytes",
                        )
                    },
                }
            )
    out.mkdir(parents=True, exist_ok=True)
    write(out / "replay.csv", comparison)
    write(out / "default.csv", rows)
    if any(r["wrong"] or r["impure_partial"] for r in comparison + rows) or any(
        r["lost"] for r in comparison if r["run"] == label(BEAM)
    ):
        raise ValueError("Phase 6 readiness check failed")
    print(
        "Paired replay and independent confirmation passed", digest(seal.read_bytes())
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("before", "replay", "fresh", "inputs", "out"):
        parser.add_argument(key, type=Path)
    parser.add_argument(
        "--replica",
        action="store_true",
        help="Verify locally regenerated volumes against their own manifest",
    )
    audit(**vars(parser.parse_args()))
