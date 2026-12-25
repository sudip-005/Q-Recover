"""Phase 5.1 export, reporting and cohort integrity regressions."""

import csv
import json
import shutil
import subprocess
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")

from phase4.prefix_score import predict
from phase4.reader import extent_key
from phase5 import fixtures
from phase5.evaluate import validate_report
from phase5.reader import CALLS, PINNED, choose, search
from phase5.recheck import check
from phase5.search import State
from test_phase5 import synthetic


def test_distinct_sequences_not_segmentation():
    spans = [[0, 4096], [4096, 4096], [0, 8192], [12288, 4096]]
    a = State((0, 1), quality=-1, size=6000)
    b = State((2,), quality=-1.1, size=6000)
    c = State((0, 3), quality=-1.2, size=6000)
    assert choose([a, b], spans) == a
    assert choose([a, b, c], spans) is None
    assert extent_key([(0, 4096), (4096, 1904)]) != extent_key(
        [(4096, 1904), (0, 4096)]
    )


@pytest.mark.parametrize("bad", [{}, {0: ((0, 4096), (32768, 4096))}])
def test_unconfirmed_never_written(tmp_path, bad):
    photo, _, graph = synthetic()
    records, _, logs = search(graph, tmp_path, "greedy", 42, "calls", confirmation=bad)
    assert records[0]["reason"] == "unconfirmed_path"
    assert records[0]["status"] == "partial"
    assert not list(tmp_path.glob("*.jpg"))
    assert (tmp_path / records[0]["name"]).read_bytes() == photo[:4096]
    assert logs[0]["decision"] == "unconfirmed_path"
    assert logs[0]["candidate_bytes"] == len(photo)


def test_search_cutoff_never_certifies_a_single_candidate(monkeypatch, tmp_path):
    from phase5 import reader

    photo, _, graph = synthetic()

    def interrupted(_method, _expand, _depth, budget, _seed):
        budget.cut = True
        return [State((0, 1), quality=-1, size=len(photo))], 1

    monkeypatch.setattr(reader, "solve", interrupted)
    records, _, logs = search(graph, tmp_path, "beam", 42, "calls")
    assert records[0]["reason"] == "incomplete_search"
    assert records[0]["status"] == "partial"
    assert logs[0]["cut"] and logs[0]["margin"] is None
    assert not list(tmp_path.glob("*.jpg"))


def test_modified_weights_rejected_before_loading(tmp_path, monkeypatch):
    import phase4.prefix_score as score

    monkeypatch.setattr(score, "features", lambda _: None)
    (tmp_path / "prefix42.npz").write_bytes(b"not a valid model")
    with pytest.raises(ValueError, match="Unexpected checkpoint"):
        predict({}, "prefix", tmp_path, expected=PINNED)


@pytest.mark.parametrize(
    "attack",
    [
        "overspend",
        "raised_limit",
        "missing",
        "duplicate",
        "cut",
        "checkpoint",
        "ambiguous",
    ],
)
def test_scoring_checks(attack):
    row = {
        "header": 0,
        "status": "complete",
        "evaluations": 1,
        "ambiguous": False,
        "score": -1,
        "cut": False,
    }
    report = {
        "outputs": [{"header": 0, "status": "complete"}],
        "search": [row],
        "method": "beam",
        "regime": "calls",
        "seed": 42,
        "policy": "beam-512-v1",
        "checkpoints": PINNED,
        "limit": CALLS,
    }
    config = ("calls", "beam", 42)
    validate_report(report, config)
    if attack == "overspend":
        row["evaluations"] = CALLS + 1
    elif attack == "raised_limit":
        report["limit"] = CALLS + 100
    elif attack == "missing":
        report["search"] = []
    elif attack == "duplicate":
        report["search"].append(row)
    elif attack == "checkpoint":
        report["checkpoints"] = {}
    else:
        row[attack] = True
    with pytest.raises(ValueError):
        validate_report(report, config)


@pytest.mark.parametrize("target", ["fresh.csv", "memorization.csv", "groups.csv"])
def test_altered_false_claims_detected(tmp_path, target):
    source = Path(__file__).parent / "results/phase5"
    for name in ("groups.csv", "fresh.csv", "memorization.csv", "paired.csv"):
        shutil.copyfile(source / name, tmp_path / name)
    path = tmp_path / target
    with path.open() as f:
        rows = list(csv.DictReader(f))
    rows[0]["known_wrong" if target == "memorization.csv" else "wrong"] = "7"
    with path.open("w") as f:
        w = csv.DictWriter(f, fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)
    with pytest.raises(ValueError):
        check(tmp_path)


def test_no_extra_manifest(tmp_path):
    seal = tmp_path / "seal.json"
    seal.write_text(json.dumps({"extra.json": "bogus"}))
    with pytest.raises(ValueError, match="manifest set"):
        list(fixtures.cohort(tmp_path, seal))


@pytest.mark.parametrize(
    "error,expected", [(b"No space left on device", 3), (b"invalid volume", 1)]
)
def test_allocation_retry_is_bounded_and_specific(
    monkeypatch, tmp_path, error, expected
):
    attempts = []

    def fail(*args, **kwargs):
        attempts.append(kwargs["seed_id"])
        raise subprocess.CalledProcessError(1, ["ntfscp"], stderr=error)

    monkeypatch.setattr(fixtures, "make_group", fail)
    with pytest.raises(subprocess.CalledProcessError):
        fixtures.churn_entry(None, None, tmp_path, [], 0, "example", 123)
    assert attempts == [123, "123/retry1", "123/retry2"][:expected]
    assert not list(tmp_path.iterdir())


def test_handoff_schema_does_not_expose_positions_or_prior_labels(tmp_path):
    from phase5.evidence import candidates

    _, _, graph = synthetic()
    records, _, logs = search(graph, tmp_path, "beam", 42, "calls")
    report = {
        "method": "beam",
        "regime": "calls",
        "limit": CALLS,
        "policy": "beam-512-v1",
        "checkpoints": PINNED,
        "outputs": records,
        "search": logs,
    }
    [(header, row)] = list(candidates(report))
    assert header == 0
    assert row["margin"] is None and row["has_runner_up"] is False
    assert (
        not {
            "name",
            "header",
            "extents",
            "status",
            "decision",
            "wrong",
            "seed",
            "case",
            "group",
        }
        & row.keys()
    )
    logs[0]["runner_up_score"] = -10.0
    with pytest.raises(ValueError, match="runner-up"):
        list(candidates(report))
    report["method"] = "qiea"
    with pytest.raises(ValueError, match="policy"):
        list(candidates(report))
