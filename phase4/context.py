"""Blind JPEG prefix evidence for the fixed Phase 4 action lists."""

import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

from baseline import carve as jpeg

from .graph import BLOCK, graph, read_volume

PREFIXES = 6
LIMIT = 80000
LOCAL = ("tested", "open", "finished", "seam", "increase", "support")
MESSAGE = ("finished", "seam", "increase", "hops")


def enrich(g, raw, cache=None):
    """Probe legal histories without labels, learned scores, or claiming any file.

    Keep the history when forming ancestor/descendant links. Two transitions
    that merely share an offset need not have compatible JPEG decoder states.
    """
    spans = g["spans"].tolist()
    parts = [raw[a : a + n] for a, n in spans]
    blocks = [set(range(a, a + n, BLOCK)) for a, n in spans]
    actions = defaultdict(list)
    for k, (i, j) in enumerate(g["edges"].T.tolist()):
        if i != j:
            actions[i].append((k, j))
    local = np.zeros((len(g["attr"]), len(LOCAL)), np.float32)
    recipients = []
    messages = []
    active = defaultdict(list)
    calls = 0
    for i in np.flatnonzero(g["x"][:, 0]):
        if calls >= LIMIT:
            break
        status, seam = jpeg.continuity(parts[i])
        calls += 1
        if cache is not None:
            cache[(int(i),)] = (status, seam)
        if status == 0:
            active[i].append((seam, (), (i,), blocks[i]))
    for _ in range(jpeg.MAX_RUNS - 1):
        if not active or calls >= LIMIT:
            break
        pending = defaultdict(list)
        for root, states in active.items():
            for prior, history, path, used in states:
                data = b"".join(parts[i] for i in path)
                for k, j in actions[path[-1]]:
                    if calls >= LIMIT:
                        break
                    if used & blocks[j] or len(data) + len(parts[j]) > jpeg.MAX_BYTES:
                        continue
                    row = local[k]
                    row[0] = 1
                    if not history and g["attr"][k, 10]:
                        continue  # already rejected by the identical probe in graph()
                    buf = data + parts[j]
                    status, seam = jpeg.continuity(buf)
                    calls += 1
                    if cache is not None:
                        cache[path + (j,)] = (status, seam)
                    if status < 0 or 0 < status <= len(data):
                        continue
                    inc = math.log1p(max(0, seam - prior))
                    height = math.log1p(seam)
                    if (
                        not row[5]
                        or inc < row[4]
                        or (inc == row[4] and height < row[3])
                    ):
                        row[3:5] = height, inc
                    row[1 if not status else 2] = 1
                    row[5] += 1
                    # Residual links to all ancestors of this specific legal prefix.
                    for depth, edge in enumerate(reversed(history), 1):
                        recipients.append(edge)
                        messages.append((int(status > 0), height, inc, depth))
                    if status == 0:
                        pending[root].append(
                            (seam, history + (k,), path + (j,), used | blocks[j])
                        )
                        if len(pending[root]) > PREFIXES:
                            pending[root].sort(key=lambda x: (x[0], x[1]))
                            pending[root].pop()
        active = {
            root: sorted(states, key=lambda x: (x[0], x[1]))
            for root, states in pending.items()
        }
    local[:, 5] = np.log1p(local[:, 5])
    return {
        **g,
        "local": local,
        "to": np.asarray(recipients, dtype=np.int64),
        "message": np.asarray(messages, dtype=np.float32).reshape(-1, len(MESSAGE)),
        "context_calls": np.array(calls),
    }


def contextual(raw, cache=None):
    return enrich(graph(raw), raw, cache)


if __name__ == "__main__":
    with Path(sys.argv[2]).open("xb") as f:
        np.savez_compressed(f, **contextual(read_volume(Path(sys.argv[1]))))
