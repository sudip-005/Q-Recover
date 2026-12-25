"""Blind search and recovery. Never accepts original photos or answer keys."""

import argparse
import hashlib
import json
import math
import random
import resource
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

from baseline import carve as jpeg
from phase4.context import contextual
from phase4.graph import BLOCK, read_volume
from phase4.prefix_score import predict
from phase4.reader import STOP, export
from phase4.reader import search as reference

from .search import METHODS, SEEDS, Budget, State, solve

CALLS = 512
MILLISECONDS = 75
MODELS = Path("results/phase41/models")
REGIMES = ("calls", "time")


def choose(ends, spans):
    """Collapse physically identical reconstructions before the ambiguity test."""
    seen = set()
    for state in ends:
        remaining = state.size
        key = []
        for i in state.path:
            offset, n = spans[i]
            key.append((offset, min(n, remaining)))
            remaining -= n
        if tuple(key) in seen:
            continue
        seen.add(tuple(key))
        if len(seen) == 1:
            best = state
        else:
            if best.quality - state.quality < jpeg.MIN_MARGIN:
                return None
            break
    return best if seen else None


class Graph:
    def __init__(self, raw, g, values, cache):
        self.spans = g["spans"].tolist()
        self.chunks = [raw[a : a + n] for a, n in self.spans]
        self.blocks = [set(range(a, a + n, BLOCK)) for a, n in self.spans]
        self.headers = defaultdict(list)
        for i, (start, _) in enumerate(self.spans):
            if self.chunks[i].startswith(jpeg.SOI):
                self.headers[start].append(i)
        self.probs = defaultdict(list)
        self.impossible = set()
        if not np.isfinite(values).all():
            raise ValueError("Non-finite link score")
        for k, (i, j) in enumerate(g["edges"].T.tolist()):
            self.probs[i].append((j, float(values[k])))
            if g["attr"][k, 10]:
                self.impossible.add((i, j))
        self.stop = {}
        for i, actions in self.probs.items():
            norm = float(np.logaddexp.reduce([v for _, v in actions]))
            self.probs[i] = sorted(
                ((j, v - norm) for j, v in actions), key=lambda a: -a[1]
            )
            self.stop[i] = next(p for j, p in self.probs[i] if j == i)
        self.cache = cache


def search(graph, folder, method, seed, regime, *, calls=CALLS, ms=MILLISECONDS):
    if regime not in REGIMES or calls <= 0 or ms <= 0 or not math.isfinite(ms):
        raise ValueError("Invalid search budget")
    claimed = set()
    memo = graph.cache.copy()
    chunks, blocks = graph.chunks, graph.blocks

    def inspect(path, data):
        if path not in memo:
            memo[path] = jpeg.continuity(data)
        return memo[path]

    def expand(node, budget):
        path = node.path
        if path:
            last = path[-1]
            if graph.stop[last] >= math.log(STOP):
                return
            actions = graph.probs[last]
        else:
            actions = [(i, 0.0) for i in graph.headers[head]]
        used = claimed.union(*(blocks[k] for k in path))
        data = b"".join(chunks[k] for k in path)
        speculative = 0
        for j, p in actions:
            budget.check()
            if blocks[j] & used or len(data) + len(chunks[j]) > jpeg.MAX_BYTES:
                continue
            candidate = path + (j,)
            # Cached impossibilities are hard feasibility constraints for all methods.
            if candidate in graph.impossible or (
                candidate in memo and memo[candidate][0] < 0
            ):
                continue
            # First cover the prefix evidence and eight speculative links per node.
            # Only then spend the remaining budget on the unrestricted graph.
            if first and candidate not in graph.cache:
                if speculative >= 8:
                    continue
                speculative += 1
            budget.charge()
            buf = data + chunks[j]
            size, seam = inspect(candidate, buf)
            if size < 0 or 0 < size <= len(data):
                continue
            total = node.total + p
            initial = node.initial if path else seam
            if size:
                peak, second, third, interior = jpeg.edge_costs(buf[:size])
                if (
                    second > jpeg.MAX_SECOND_EDGE
                    or third > jpeg.MAX_THIRD_EDGE
                    or interior > jpeg.MAX_INTERIOR_EDGE
                ):
                    continue
                # Include the final stop decision and normalize by decision count.
                quality = (
                    (total + graph.stop[j]) / len(candidate)
                    - peak
                    - second / 2
                    - third / 4
                )
            else:
                quality = total - max(0, seam - initial) / 6
            yield State(candidate, total, quality, size, initial)

    results = {}
    logs = {}
    for first in (True, False):
        for head in graph.headers:
            info = logs.setdefault(
                head,
                {
                    "header": head,
                    "seconds": 0.0,
                    "evaluations": 0,
                    "cut": False,
                    "trials": 0,
                    "terminals": 0,
                    "score": None,
                    "ambiguous": False,
                    "passes": 0,
                },
            )
            if head in results or info["cut"] or info["ambiguous"]:
                continue
            start = time.perf_counter()
            budget = (
                Budget(calls=calls - info["evaluations"])
                if regime == "calls"
                else Budget(seconds=ms / 1000 - info["seconds"])
            )
            ends, trials = solve(
                method, expand, jpeg.MAX_RUNS, budget, f"{seed}/{head}"
            )
            info["seconds"] += time.perf_counter() - start
            info["evaluations"] += budget.calls
            info["trials"] += trials
            info["passes"] += 1
            info["cut"] = budget.cut
            best = choose(ends, graph.spans)
            info["terminals"] = len(ends)
            info["score"] = ends[0].quality if ends else None
            info["ambiguous"] = bool(ends and not best)
            if best:
                results[head] = (best.path, best.size)
                for i in best.path:
                    claimed.update(blocks[i])
    records = export(
        results,
        graph.headers,
        graph.probs,
        blocks,
        chunks,
        inspect,
        claimed,
        graph.spans,
        folder,
    )
    return records, len(memo) - len(graph.cache), list(logs.values())


def runs():
    yield "reference", "phase42", 0
    for regime in REGIMES:
        for method in METHODS:
            for seed in SEEDS if method in METHODS[2:] else SEEDS[:1]:
                yield regime, method, seed


def label(config):
    return "-".join(map(str, config))


def recover(image, out, models, configs, *, calls=CALLS, ms=MILLISECONDS):
    # Reserve a clean batch directory before reusing its shared action file.
    # Otherwise a pre-existing actions.npz could misidentify the scored graph.
    if len(configs) > 1:
        out.mkdir(parents=True, exist_ok=False)
    start = time.perf_counter()
    raw = read_volume(image)
    digest = hashlib.sha256(raw).hexdigest()
    cache = {}
    g = contextual(raw, cache)
    values = predict(g, "prefix", models)
    graph = Graph(raw, g, values, cache)
    base = time.perf_counter() - start
    probes = int(g["calls"]) + int(g["context_calls"])
    order = list(configs)
    random.Random(digest).shuffle(order)
    for config in order:
        regime, method, seed = config
        folder = out / label(config) if len(order) > 1 else out
        folder.mkdir(parents=True, exist_ok=False)
        start = time.perf_counter()
        if method == "phase42":
            records, n = reference(raw, g, values, folder, cache=cache)
            log = []
        else:
            records, n, log = search(
                graph, folder, method, seed, regime, calls=calls, ms=ms
            )
        elapsed = time.perf_counter() - start
        report = {
            "source_sha256": digest,
            "method": method,
            "regime": regime,
            "seed": seed,
            "limit": (calls if regime == "calls" else ms if regime == "time" else None),
            "outputs": records,
            "search": log,
            "probes": n + probes,
            "base_seconds": base,
            "search_export_seconds": elapsed,
            "seconds": base + elapsed,
            "peak_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        }
        if folder != out and (out / "actions.npz").exists():
            (folder / "actions.npz").hardlink_to(out / "actions.npz")
        else:
            np.savez_compressed(folder / "actions.npz", **g, values=values)
            if folder != out:
                (out / "actions.npz").hardlink_to(folder / "actions.npz")
        (folder / "report.json").write_text(json.dumps(report, allow_nan=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--models", type=Path, default=MODELS)
    parser.add_argument("--method", choices=(*METHODS, "all"), default="beam")
    parser.add_argument("--regime", choices=REGIMES, default="calls")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--calls", type=int, default=CALLS)
    parser.add_argument("--ms", type=float, default=MILLISECONDS)
    a = parser.parse_args()
    configs = list(runs()) if a.method == "all" else [(a.regime, a.method, a.seed)]
    recover(a.image, a.out, a.models, configs, calls=a.calls, ms=a.ms)
