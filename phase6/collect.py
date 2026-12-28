"""Run the pinned reader in isolation, then label whole files using original bytes."""

import argparse
import json
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from benchmark.photos import digest
from benchmark.pilot import save
from phase4.data import PROJECT, isolated
from phase4.evaluate import check
from phase4.prefix_eval import verify
from phase5.evaluate import validate_report
from phase5.reader import MODELS

from .fixtures import PER_SOURCE, cohort
from .runtime import load_model

RESULTS = PROJECT / "results/phase6"


@contextmanager
def isolated_report(item, out, *, screening=False):
    _, image, keys, _, entry = item
    if digest(image.read_bytes()) != entry["image_sha256"]:
        raise ValueError("Input changed")
    with TemporaryDirectory(dir=out) as tmp:
        root = Path(tmp)
        cmd = isolated(image, root, keys)
        for source, name in (
            (MODELS, "models"),
            (PROJECT / "phase5", "phase5"),
            (PROJECT / "phase6", "phase6"),
        ):
            cmd += ["--ro-bind", str(source.resolve()), "/" + name]
        subprocess.run(
            cmd
            + [
                sys.executable,
                "-B",
                "-m",
                "phase6.screen" if screening else "phase6.observe",
            ],
            check=True,
            timeout=300,
            stdin=subprocess.DEVNULL,
        )
        folder = root / "files"
        row = check(item, folder, "beam")
        report = json.loads((folder / "report.json").read_text())
        validate_report(report, ("calls", "beam", 42))
        yield folder, row, report


def one(job):
    item, out = job
    group, image, _, _, entry = item
    with isolated_report(item, out) as (_, row, report):
        wrong = set(row["wrong"])
        examples = [
            {"features": r["evidence"], "exact": r["header"] not in wrong}
            for r in report["outputs"]
            if r["status"] == "complete"
        ]
        # For the paired diagnostic only. These keys never enter the feature matrix.
        if group.startswith("test-") and entry["case"] == "bit_error":
            complete = [r for r in report["outputs"] if r["status"] == "complete"]
            for example, r in zip(examples, complete, strict=True):
                example["header"] = r["header"]
        if len(examples) != row["counts"]["exact"] + len(wrong):
            raise ValueError("Inconsistent evidence")
    record = {
        "group": group,
        "case": entry["case"],
        "image": entry["image_sha256"],
        "graph": row["graph"],
        "counts": row["counts"],
        "candidates": examples,
    }
    save(out / (image.stem + ".json"), record)
    return image.stem


def collect(root, out, arm, seal, jobs, *, study=None):
    if arm == "test" and (study or load_model())["seal"] != digest(seal.read_bytes()):
        raise ValueError("Estimator trained on a different cohort")
    verify(MODELS)
    items = cohort(root, seal, arm)
    if len({item[1].stem for item in items}) != len(items):
        raise ValueError("Repeated volume")
    out.mkdir(parents=True, mode=0o700, exist_ok=False)
    names = []
    with ProcessPoolExecutor(jobs) as pool:
        for name in pool.map(one, [(i, out) for i in items]):
            names.append(name)
            print(arm, len(names), len(items), flush=True)
    save(
        out / "index.json",
        {
            "arm": arm,
            "seal": digest(seal.read_bytes()),
            "records": {
                name: digest((out / (name + ".json")).read_bytes()) for name in names
            },
        },
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("arm", choices=PER_SOURCE)
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--seal", type=Path, default=RESULTS / "seal.json")
    p.add_argument("--jobs", type=int, default=4)
    collect(**vars(p.parse_args()))
