"""Run an independent replication. Never replace the deployed study or its seal."""

import argparse
import json
from pathlib import Path

from benchmark.photos import digest

from .collect import collect
from .counter import paired
from .report import report
from .train import fit


def replicate(root, out, jobs):
    out.mkdir(parents=True, mode=0o700, exist_ok=False)
    seal = out / "seal.json"
    seal.write_bytes((root / "seal.json").read_bytes())
    training, validation, test = (out / arm for arm in ("fit", "validation", "test"))
    for arm in ("fit", "validation"):
        collect(root, out / arm, arm, seal, jobs)
    fit(training, validation, out / "frozen", seal)
    path = out / "frozen/model.json"
    blob = path.read_bytes()
    model = json.loads(blob)
    lock = digest(blob)
    (out / "frozen/model.sha256").write_text(lock + "\n")
    collect(root, test, "test", seal, jobs, study=model)
    if digest(path.read_bytes()) != lock:
        raise ValueError("Replication model changed during test")
    report(
        training,
        validation,
        test,
        out / "trial",
        seal=seal,
        study=model,
        model_sha=lock,
    )
    paired(root, test, out / "controls", jobs, seal=seal, study=model)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--jobs", type=int, default=4)
    replicate(**vars(p.parse_args()))
