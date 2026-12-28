"""Budgeted search over a tree of feasible JPEG prefixes.

The state is the ordered path, not just the last run. A chromosome uses one
byte per depth to prioritize a decoder-valid branch. No genotype contains
addresses or bytes to write to a file.
"""

import math
import random
import time
from dataclasses import dataclass

METHODS = ("greedy", "beam", "anneal", "genetic", "qiea")
SEEDS = (42, 43, 44)
WIDTH = 4
POP = 8
GENERATIONS = 12
BITS = 8
MASK = (1 << BITS) - 1


class Exhausted(Exception):
    """Stop before starting the next indivisible evaluation."""


class Budget:
    def __init__(self, calls=None, seconds=None):
        if (calls is not None and (type(calls) is not int or calls < 0)) or (
            seconds is not None
            and (type(seconds) not in (int, float) or not math.isfinite(seconds))
        ):
            raise ValueError("Invalid budget")
        self.cap = calls
        self.deadline = None if seconds is None else time.perf_counter() + seconds
        self.calls = 0
        self.cut = False

    def check(self):
        if self.deadline is not None and time.perf_counter() >= self.deadline:
            raise Exhausted

    def charge(self):
        self.check()
        if self.cap is not None and self.calls >= self.cap:
            raise Exhausted
        self.calls += 1


@dataclass(frozen=True, slots=True)
class State:
    path: tuple = ()
    total: float = 0.0
    quality: float = 0.0
    size: int = 0
    initial: float = 0.0


class Amplitudes:
    """Real unit vectors. Sample one with probability beta squared."""

    def __init__(self, n):
        self.pairs = [(math.sqrt(0.5), math.sqrt(0.5))] * n

    def sample(self, rng):
        return sum((rng.random() < b * b) << i for i, (_, b) in enumerate(self.pairs))

    def rotate(self, best, angle=math.pi / 32):
        for i, (a, b) in enumerate(self.pairs):
            # A bounded rotation preserves a small chance of exploring either bit.
            theta = math.atan2(b, a)
            target = theta + (angle if best >> i & 1 else -angle)
            theta = min(math.pi / 2 - angle, max(angle, target))
            self.pairs[i] = (math.cos(theta), math.sin(theta))


def evolve(method, n, rng, fitness, finished):
    """Use the same all-zero incumbent and at most 96 decoding attempts."""
    initial = (fitness(0), 0)
    if finished():
        return
    if method == "anneal":
        value, code = initial
        steps = GENERATIONS * POP
        for k in range(1, steps):
            candidate = code ^ (1 << rng.randrange(n))
            score = fitness(candidate)
            if finished():
                return
            temp = 0.5 * (0.01 ** (k / (steps - 1)))
            if score >= value or rng.random() < math.exp((score - value) / temp):
                value, code = score, candidate
        return
    quantum = Amplitudes(n) if method == "qiea" else None
    elite = [initial]
    for generation in range(GENERATIONS):
        pool = list(elite)
        for _ in range(POP - int(generation == 0)):
            if quantum:
                code = quantum.sample(rng)
            elif not generation:
                code = rng.getrandbits(n)
            else:
                a, b = (rng.choice(elite)[1] for _ in range(2))
                mask = rng.getrandbits(n)
                code = ((a & mask) | (b & ~mask)) ^ (1 << rng.randrange(n))
            pool.append((fitness(code), code))
            if finished():
                return
        elite = sorted(pool, key=lambda x: x[0], reverse=True)[: POP // 2]
        if quantum:
            quantum.rotate(elite[0][1])


def solve(method, expand, depth, budget, seed=42):
    """Expand each prefix once. Keep every fully verified terminal found."""
    if method not in (*METHODS, "exhaustive"):
        raise ValueError("Unknown solver")
    root = State()
    todo = {()}
    children = {}
    ends = []
    terminal_scores = {}
    trials = 0

    def visit(node):
        budget.check()
        if node.path not in children:
            todo.remove(node.path)
            choices = []
            for state in expand(node, budget):
                if state.size:
                    ends.append(state)
                    terminal_scores[node.path] = max(
                        terminal_scores.get(node.path, -math.inf), state.quality
                    )
                elif len(state.path) < depth:
                    choices.append(state)
                    todo.add(state.path)
            children[node.path] = sorted(choices, key=lambda s: s.quality, reverse=True)
        return children[node.path]

    def fitness(code):
        nonlocal trials
        trials += 1
        node = root
        best = None
        for _ in range(depth):
            choices = visit(node)
            if node.path in terminal_scores:
                best = max(
                    best if best is not None else -math.inf, terminal_scores[node.path]
                )
                if method == "greedy":
                    break
            if not choices:
                break
            node = choices[(code & MASK) % len(choices)]
            code >>= BITS
        # Reward verified paths first. Otherwise favor deeper viable prefixes.
        if best is not None:
            return 1 + 1 / (1 - best)
        return (len(node.path) + 1 / (1 - node.quality)) / (depth + 1)

    try:
        if method in ("beam", "exhaustive"):
            beam = [root]
            for _ in range(depth):
                active = [child for parent in beam for child in visit(parent)]
                if not active:
                    break
                beam = sorted(active, key=lambda s: s.quality, reverse=True)
                if method == "beam":
                    beam = beam[:WIDTH]
        elif method == "greedy":
            fitness(0)
        else:
            evolve(method, depth * BITS, random.Random(seed), fitness, lambda: not todo)
    except Exhausted:
        budget.cut = True
    return sorted(ends, key=lambda s: s.quality, reverse=True), trials
