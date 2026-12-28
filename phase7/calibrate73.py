"""Calibrate a family of warning tests on clean controls only."""

import argparse
import json
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from benchmark.pilot import save
from phase6.forensics import features, strongest
from phase6.screen import screen

from .fixtures import verified

CALIBRATION = "a7068492e2a3b43340c286f4327d921e8b901feb8a980691e3e323a347ee40b3"
TEST = "2abc953355c71cc0387effb88920eb64526a9d4667df6266dcb286666677ecd7"


def extract(job):
    keys, key = job
    data = verified(keys / (key + ".jpg"), key)
    return features(data, screen(data))


def upper(scores, q):
    return sorted(scores)[math.ceil(q * (len(scores) + 1)) - 1]


def fit(pilot, trial, out, jobs):
    groups = json.loads((pilot / "private/manifest.json").read_bytes())["groups"]
    train = [p["sha256"] for g in groups if g["split"] == "train" for p in g["photos"]]
    clean = json.loads(verified(trial / "private/calibration.json", CALIBRATION))
    calibration = [p["sha256"] for pp in clean.values() for p in pp]
    if (
        len(train) != 210
        or len(calibration) != 360
        or len(set(train + calibration)) != 570
    ):
        raise ValueError("Wrong calibration cohorts")
    with ProcessPoolExecutor(jobs) as pool:
        first = list(pool.map(extract, [(pilot / "private", key) for key in train]))
        second = list(
            pool.map(extract, [(trial / "private", key) for key in calibration])
        )
    scales = [upper([row[j]["score"] for row in first], 0.98) for j in range(3)]
    values = [strongest(row, scales)["strength"] for row in second if row]
    if len(values) < 350:
        raise ValueError("Insufficient supported controls")
    cutoff = upper(values, 0.975)
    out.mkdir(exist_ok=False, parents=True)
    save(out / "scores.json", {"train": first, "calibration": second})
    save(
        out / "policy.json",
        {
            "scales": scales,
            "cutoff": cutoff,
            "supported": len(values),
            "alerts": sum(v > cutoff for v in values),
        },
    )
    print((out / "policy.json").read_text())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("pilot", "trial", "out"):
        p.add_argument(key, type=Path)
    p.add_argument("--jobs", type=int, default=2)
    fit(**vars(p.parse_args()))
