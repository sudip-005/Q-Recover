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


def test_grouped_interval_averages_seeds_without_tripling_n():
    from phase5.report import interval

    def rows(hits):
        return [
            {"group": f"images-{i}", "counts": {"exact": hits, "intact": 10}}
            for i in range(5)
        ]

    delta = interval([rows(9), rows(10), rows(8)], [rows(10)])
    assert delta["difference_pp"] == delta["lower_pp"] == delta["upper_pp"] == -10
    with pytest.raises(ValueError):
        interval([rows(9)], [rows(9)[:-1]])


def test_report_rejects_different_graphs(tmp_path):
    import json

    from phase5.reader import label, runs
    from phase5.report import load

    (tmp_path / "index.json").write_text(json.dumps([["group", "case", "volume"]]))
    row = {
        "group": "group",
        "case": "case",
        "volume": "volume",
        "scores": "scores",
        "graph": "1",
    }
    data = {label(c): row.copy() for c in runs()}
    data["calls-beam-42"]["graph"] = "2"
    (tmp_path / "volume.json").write_text(json.dumps(data))
    with pytest.raises(ValueError, match="Unpaired scores"):
        load(tmp_path, 1)


@pytest.mark.parametrize("method", METHODS)
def test_malformed_xmp_is_not_exported_even_with_valid_pixels(tmp_path, method):
    from phase4.acceptance import XMP
    from test_acceptance import packet

    data = packet(XMP + b"<metadata>\xff</metadata>")
    raw = data.ljust(math.ceil(len(data) / BLOCK) * BLOCK, b"\0")
    g = {
        "spans": np.array([[0, len(raw)]]),
        "edges": np.array([[0], [0]]),
        "attr": np.zeros((1, 13)),
    }
    graph = Graph(raw, g, np.zeros(1), {})
    out, _, _ = search(graph, tmp_path, method, 42, "calls")
    assert out[0]["reason"] == "invalid_xmp" and out[0]["status"] == "rejected"
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("method", METHODS)
def test_shared_tail_does_not_create_two_complete_files(tmp_path, method):
    data = sample()
    raw = data[:BLOCK] + data
    raw = raw.ljust(math.ceil(len(raw) / BLOCK) * BLOCK, b"\0")
    g = {
        "spans": np.array(
            [[0, BLOCK], [BLOCK, BLOCK], [2 * BLOCK, len(raw) - 2 * BLOCK]]
        ),
        "edges": np.array([[0, 0, 1, 1, 2], [0, 2, 1, 2, 2]]),
        "attr": np.zeros((5, 13)),
    }
    graph = Graph(raw, g, np.array([0.0, 4.0, 0.0, 6.0, 0.0]), {})
    records, _, _ = search(graph, tmp_path, method, 42, "calls")
    assert len(records) == 2 and all(r["status"] == "partial" for r in records)
    assert records[0]["reason"] == "competing_header"
    assert not list(tmp_path.glob("*.jpg"))
    assert [r["extents"] for r in records] == [[[0, BLOCK]], [[BLOCK, BLOCK]]]


def test_batch_refuses_preexisting_action_file(tmp_path):
    from phase5.reader import MODELS, recover, runs

    graph = tmp_path / "actions.npz"
    graph.write_bytes(b"stale")
    with pytest.raises(FileExistsError):
        recover(tmp_path / "input.img", tmp_path, MODELS, list(runs()))
    assert graph.read_bytes() == b"stale"


def test_published_groups_reconstruct_intervals():
    from pathlib import Path

    from phase5.recheck import check

    assert check(Path(__file__).parent / "results/phase5") == 16
