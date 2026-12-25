"""Small directed graphs with an independent combinatorial optimum."""

import csv
import math
import random
import sys
import time
from collections import defaultdict
from itertools import combinations, pairwise

from .search import METHODS, SEEDS, Budget, State, solve

DEPTH = 8
END = 10
CAP = 64


def instance(index):
    rng = random.Random(50000 + index)
    # Two different hypotheses can occupy the same physical block.
    blocks = list(range(END + 1))
    blocks[6] = blocks[3]
    costs = {}
    for i in range(END):
        weights = {}
        for j in range(i + 1, END + 1):
            if j == END and (not i or index % 8 == 0):
                continue
            if rng.random() < 0.75:
                weights[j] = math.exp(rng.uniform(-2, 2))
        norm = 1 + sum(weights.values())  # unit weight for stopping
        for j, w in weights.items():
            costs[i, j] = math.log(w / norm)
    return blocks, costs


def oracle(blocks, costs):
    # Enumerate subsets independently of solver state, pruning and budgets.
    best = 0.0
    for n in range(1, DEPTH):
        for inner in combinations(range(1, END), n):
            path = (0, *inner, END)
            if len({blocks[i] for i in path}) != len(path):
                continue
            if all(link in costs for link in pairwise(path)):
                score = sum(costs[link] for link in pairwise(path))
                best = max(best, math.exp(score / len(path)))
    return best


def trial(data, method, seed, cap=CAP):
    blocks, costs = data

    def expand(node, budget):
        used = {blocks[i] for i in node.path}
        last = node.path[-1] if node.path else 0
        for j in range(last + 1, END + 1):
            if blocks[j] in used or (last, j) not in costs:
                continue
            budget.charge()
            path = node.path + (j,)
            total = node.total + costs[last, j]
            done = j == END
            yield State(path, total, total / (len(path) + int(done)), int(done))

    t = time.perf_counter()
    meter = Budget(calls=None if method == "exhaustive" else cap)
    ends, _ = solve(method, expand, DEPTH, meter, seed)
    elapsed = time.perf_counter() - t
    for state in ends:
        if len({blocks[j] for j in state.path}) != len(state.path):
            raise ValueError("Repeated block")
    return (math.exp(ends[0].quality) if ends else 0.0), meter.calls, elapsed


def benchmark(count=128):
    groups = defaultdict(list)
    for i in range(count):
        data = instance(i)
        optimum = oracle(*data)
        for method in ("exhaustive", *METHODS):
            for seed in SEEDS if method in METHODS[2:] else SEEDS[:1]:
                score, calls, elapsed = trial(data, method, seed)
                gap = optimum - score
                if gap < -1e-12 or (method == "exhaustive" and abs(gap) > 1e-12):
                    raise ValueError("Oracle mismatch")
                groups[method, seed].append((gap, calls, elapsed, optimum))
    for (method, seed), rows in groups.items():
        gaps, calls, elapsed, optima = zip(*rows, strict=True)
        yield [
            method,
            seed,
            count,
            sum(o == 0 for o in optima),
            sum(g < 1e-12 for g in gaps),
            round(sum(gaps) / count, 6),
            round(max(gaps), 6),
            sum(calls),
            round(sum(elapsed), 6),
        ]


if __name__ == "__main__":
    table = csv.writer(sys.stdout, lineterminator="\n")
    table.writerow(
        [
            "method",
            "seed",
            "graphs",
            "no_path",
            "optimal",
            "mean_gap",
            "max_gap",
            "evaluations",
            "seconds",
        ]
    )
    table.writerows(benchmark())
