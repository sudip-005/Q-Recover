"""Verify four private archives and compare their outputs with committed results."""

import argparse
import csv
import hashlib
import io
import json
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

from phase7.check import check
from phase7.report import peak
from phase7.report72 import rebuild as transfer
from phase7.report73 import rebuild as integrity
from phase7.verify71 import verify

from .tables import ENGINES, FIELDS, RESULTS, check_tables

WAVES = {
    "7": (
        check,
        "e2b2f443eca47ad7f75462228d9ec9e07f20f590bbf1d64177d9e0d2433a318b",
        {"summary.json", "sources.csv", "scenarios.csv", "solvers.csv", "nist.csv"},
    ),
    "71": (
        verify,
        "5bef26556b6222e265ad6fcd7ca782ed1b65f0f91d817ab0cff7dd42e253a446",
        {"audit.json"},
    ),
    "72": (
        transfer,
        "633859c6b49bde222c7c9302b3d7ff8e29bb3003721fd24acac393122091ea7c",
        {"results.json"},
    ),
    "73": (
        integrity,
        "313e48e91f7861b510f860337118e335fa33a64cb4cacfc2a019d81cdf08ecc5",
        {"results.json"},
    ),
}


def public_counts(folder):
    """Export group-level integers only. No per-photo identifiers or placement maps."""
    groups = defaultdict(list)
    for path in sorted((folder / "observations").glob("*.json")):
        row = json.loads(path.read_bytes())
        if row["case"] != "copies" and row["tool"] in ENGINES:
            groups[row["group"], row["tool"]].append(
                (row, peak(folder / "profile" / path.name, row["tool"]))
            )
    labels = defaultdict(dict)
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(FIELDS)
    for (group, tool), rows in sorted(groups.items()):
        source = group.split("-")[0]
        idx = labels[source].setdefault(group, len(labels[source]) + 1)
        counts = [sum(r["counts"].get(k, 0) for r, _ in rows) for k in FIELDS[4:-2]]
        writer.writerow(
            [
                source,
                idx,
                tool,
                len(rows),
                *counts,
                round(sum(r["seconds"] for r, _ in rows) * 1e9),
                max(v for _, v in rows),
            ]
        )
    return output.getvalue().encode()


def replay(parent):
    with TemporaryDirectory() as temp:
        for wave, (build, expected, names) in WAVES.items():
            root = parent / ("records" + wave)
            if (
                hashlib.sha256((root / "inventory.json").read_bytes()).hexdigest()
                != expected
            ):
                raise ValueError(f"Unexpected evidence for {wave}")
            out = Path(temp) / wave
            build(root, out)
            if {p.name for p in out.iterdir()} != names:
                raise ValueError(f"Incomplete outputs in {wave}")
            for name in sorted(names):
                if (out / name).read_bytes() != (
                    RESULTS / ("phase" + wave) / name
                ).read_bytes():
                    raise ValueError(f"Difference in {wave}/{name}")
                print("Matched", wave, name)
        if (
            public_counts(parent / "records7")
            != (RESULTS / "phase8/groups.csv").read_bytes()
        ):
            raise ValueError("Released group counts differ from the observations")
        check_tables()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "parent",
        type=Path,
        help="Parent directory of records7, records71, records72 and records73",
    )
    replay(parser.parse_args().parent)
