"""Read a small controlled NTFS image using the prefix graph or matched controls."""

import argparse
import hashlib
import json
import resource
import time
from pathlib import Path

import numpy as np

from .context import enrich
from .graph import graph, read_volume
from .prefix_score import METHODS, predict
from .reader import predict as original
from .reader import search

COMPARISON = ("gnn", "rule", *METHODS)


def heuristic(g):
    """Non-trained comparator using the same prefix evidence and future links."""
    e = g["attr"]
    s, t = g["edges"]
    a = g["local"]
    end = a[:, 2].copy()
    end[g["to"][g["message"][:, 0] > 0]] = 1
    scores = 7 * end + 3 * a[:, 1] - a[:, 4] - 0.2 * e[:, 1] - 0.2 * e[:, 2]
    return np.where(s == t, np.where(g["x"][s, 1], 5.0, -5.0), scores)


def recover(image, out, models, reference, methods):
    start = time.perf_counter()
    raw = read_volume(image)
    g = graph(raw)
    digest = hashlib.sha256(raw).hexdigest()
    base_time = time.perf_counter() - start
    initial = int(g["calls"])
    cache = {}
    begin = time.perf_counter()
    g = enrich(g, raw, cache)
    extra = time.perf_counter() - begin
    for m in methods:
        start = time.perf_counter()
        folder = out / m / image.stem / "files" if len(methods) > 1 else out
        folder.mkdir(parents=True, exist_ok=False)
        if m == "gnn":
            values = original(g, "gnn", reference)
        elif m == "rule":
            values = heuristic(g)
        else:
            values = predict(g, m, models)
        records, calls = search(
            raw, g, values, folder, cache=None if m == "gnn" else cache
        )
        report = {
            "method": m,
            "source_sha256": digest,
            "outputs": records,
            "seconds": time.perf_counter()
            - start
            + base_time
            + (0 if m == "gnn" else extra),
            "probes": initial + calls + (0 if m == "gnn" else int(g["context_calls"])),
            "peak_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        }
        np.savez_compressed(folder / "actions.npz", **g, values=values)
        (folder / "report.json").write_text(json.dumps(report) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("image", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--models", type=Path, default=Path("results/phase41/models"))
    p.add_argument("--reference", type=Path, default=Path("results/phase4/models"))
    p.add_argument("--method", choices=(*COMPARISON, "all"), default="prefix")
    a = p.parse_args()
    recover(
        a.image,
        a.out,
        a.models,
        a.reference,
        COMPARISON if a.method == "all" else (a.method,),
    )
