"""Small solver oracles, physical constraints, explicit stops and budget tests."""

import math
import random

import pytest

np = pytest.importorskip("numpy")

from benchmark.score import verify_copy
from phase5.reader import BLOCK, Graph, choose, search
from phase5.search import METHODS, Amplitudes, Budget, State, solve
from phase5.tiny import instance, oracle, trial
from test_phase1 import sample


def test_rotate_and_sample():
    q = Amplitudes(2)
    rng = random.Random(7)
    assert {q.sample(rng) for _ in range(100)} == set(range(4))
    for _ in range(50):
        q.rotate(1)
        for a, b in q.pairs:
            assert math.isclose(a * a + b * b, 1)
    assert sum(q.sample(rng) == 1 for _ in range(1000)) > 920
    for _ in range(20):
        q.rotate(2)
    assert sum(q.sample(rng) == 2 for _ in range(1000)) > 920


@pytest.mark.parametrize("method", (*METHODS, "exhaustive"))
def test_oracle(method):
    for i in range(16):
        data = instance(i)
        opt = oracle(*data)
        actual, calls, _ = trial(data, method, 43)
        assert actual <= opt + 1e-12
        if method == "exhaustive":
            assert actual == pytest.approx(opt)
        else:
            assert calls <= 64
            assert trial(data, method, 43)[:2] == (actual, calls)
        if i % 8 == 0:
            assert opt == actual == 0


@pytest.mark.parametrize("method", METHODS)
def test_budget(method):
    def expand(state, budget):
        for i in range(12):
            budget.charge()
            yield State((*state.path, i), quality=-i, size=1)

    for b in (Budget(calls=2), Budget(seconds=0)):
        ends, _ = solve(method, expand, 2, b)
        assert b.cut
        assert len(ends) == b.calls == (b.cap or 0)


def synthetic(stop=False):
    photo = sample()
    raw = photo.ljust(math.ceil(len(photo) / BLOCK) * BLOCK, b"\0")
    # Node two spans part of node one. Node three starts in the first cluster.
    spans = [
        [0, BLOCK],
        [BLOCK, len(raw) - BLOCK],
        [2 * BLOCK, len(raw) - 2 * BLOCK],
        [0, 2 * BLOCK],
    ]
    edges = [(0, 0), (0, 1), (0, 3), (1, 1), (1, 2), (2, 2), (3, 3)]
    scores = [20 if stop else -10, 5, 10, 5, -5, 0, 0]
    g = {
        "spans": np.array(spans),
        "edges": np.array(edges).T,
        "attr": np.zeros((len(edges), 13)),
    }
    return photo, raw, Graph(raw, g, np.asarray(scores), {})


@pytest.mark.parametrize("method", METHODS)
@pytest.mark.parametrize("stop", [True, False])
def test_recovery(tmp_path, method, stop):
    photo, raw, graph = synthetic(stop)
    records, _, log = search(graph, tmp_path, method, 42, "calls", calls=10)
    assert len(records) == 1
    r = records[0]
    assert r["status"] == ("partial" if stop else "complete")
    data = (tmp_path / r["name"]).read_bytes()
    verify_copy(raw, r, data)
    assert data == (photo[:BLOCK] if stop else photo)
    assert log[0]["evaluations"] <= 10
    assert len(r["extents"]) == 1 + int(not stop)


def test_ambiguity_and_duplicate_extents():
    spans = [[0, 4096], [4096, 4096], [4096, 8192], [12288, 4096]]
    winner = State((0, 1), quality=-1, size=5000)
    alternative = State((0, 2), quality=-1.01, size=5000)
    competitor = State((0, 3), quality=-1.05, size=5000)
    assert choose([winner, alternative], spans) == winner
    assert choose([winner, alternative, competitor], spans) is None


def test_shared_budget_during_retry(tmp_path):
    _, _, graph = synthetic(True)
    _, _, log = search(graph, tmp_path, "beam", 42, "calls", calls=3)
    assert log[0]["passes"] == 2
    assert log[0]["cut"] and log[0]["evaluations"] == 3
    with pytest.raises(ValueError):
        search(graph, tmp_path, "beam", 42, "time", ms=math.nan)
