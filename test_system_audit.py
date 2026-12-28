"""Post-wave tests use generated data and do not select on held-out scores."""

import json
import random
import shutil

import pytest

from benchmark.score import verify_copy
from phase6.demo import sample
from phase7.raw import run as raw_run


@pytest.mark.parametrize("seed", [5, 29, 101])
@pytest.mark.parametrize("kind", ["transposed", "remote", "lost"])
def test_raw_cluttered_layouts(tmp_path, seed, kind):
    rng = random.Random(seed)
    data = sample(seed)
    sector = 512
    whole = len(data) // sector
    i = rng.randint(11, whole // 2) * sector
    j = rng.randint(whole // 2 + 1, whole - 2) * sector
    a, b, c = data[:i], data[i:j], data[j:]
    blank = bytes((-len(data)) % sector)
    fill = bytes([rng.randint(1, 254)]) * sector * 100
    if kind == "transposed":
        blob = a + c + blank + b + fill
    else:
        clutter = b"".join(
            rng.randbytes(510) + b"\xff\xe1" + rng.randbytes(512) for _ in range(250)
        )
        blob = a + clutter + (b + c + blank if kind == "remote" else bytes(sector))
    image = tmp_path / "raw"
    image.write_bytes(blob)
    dest = tmp_path / "out"
    raw_run(image, dest)
    records = json.loads((dest / "report.json").read_bytes())["outputs"]
    row = next(r for r in records if r["header"] == 0)
    if kind == "lost":
        assert row["status"] == "rejected"
    else:
        assert row["status"] == "review"
        restored = (dest / row["name"]).read_bytes()
        assert restored == data
        verify_copy(blob, row, restored)


def test_single_scan_header_mismatch():
    from recover import validate_jpeg

    a = bytearray(sample(4))
    start = a.find(b"\xff\xda", 4096)
    assert start > 0
    a[start + 5] = a[start + 7]
    with pytest.raises(ValueError, match="sequential scan"):
        validate_jpeg(bytes(a))


def test_truncated_ntfs():
    from types import SimpleNamespace

    from recover import volume_bitmap

    v = SimpleNamespace(
        sector_size=512,
        cluster_size=4096,
        boot_sector=SimpleNamespace(NumberSectors=128),
    )
    with pytest.raises(ValueError, match="length"):
        volume_bitmap(v, 8192)
    v.mft = SimpleNamespace(get=lambda name: SimpleNamespace(size=lambda: 1))
    with pytest.raises(ValueError, match="bitmap"):
        volume_bitmap(v, 128 * 512)


def test_mixed_targets_and_repeated_provenance(tmp_path):
    from benchmark.score import score_outputs

    raw = b"abcdefgh"
    parts = [
        {"header": i, "status": "complete", "extents": [[i, 4]], "name": str(i)}
        for i in [0, 4]
    ]
    truth = {0: raw[:4], 4: raw[4:]}
    for h, data in truth.items():
        (tmp_path / str(h)).write_bytes(data)
    counts = score_outputs(raw, tmp_path, parts, truth, {4})
    assert counts["exact"] == counts["wrong"] == 1
    with pytest.raises(ValueError, match="duplicate"):
        score_outputs(raw, tmp_path, [*parts, parts[0]], truth, False)
    with pytest.raises(ValueError, match="Overlapping"):
        verify_copy(raw, {"header": 0, "extents": [[0, 3], [2, 2]]}, b"abccd")
    with pytest.raises(ValueError, match="provenance"):
        verify_copy(raw, {"header": 0, "extents": []}, b"")


def test_training_split_and_repeated_graphs():
    from phase4.splits import separate, unique_examples

    a = {
        "name": "a",
        "group": "train",
        "graph": "graph-a",
        "labels": "lab",
        "subjects": [["file", "pixels", 0]],
    }
    b = dict(a, name="b")
    assert unique_examples([1, 2], [a, b]) == [1]
    with pytest.raises(ValueError, match="conflicting"):
        unique_examples([1, 2], [a, dict(b, labels="altered")])
    validation = dict(b, group="validation", graph="graph-b", subjects=[["x", "y", 31]])
    with pytest.raises(ValueError, match="overlap"):
        separate([a], [validation])
    separate([a], [dict(validation, subjects=[["x", "y", 255]])])


def test_cut_search_does_not_occupy_later_header(monkeypatch, tmp_path):
    import numpy as np

    from baseline.carve import SOI
    from phase5 import reader
    from phase5.search import State

    h = SOI + bytes(4096 - len(SOI))
    raw = h + h + b"c" * 4096
    g = {
        "spans": np.array([[0, 4096], [4096, 4096], [8192, 4096]]),
        "edges": np.array([[0, 0, 1, 1, 2], [0, 2, 1, 2, 2]]),
        "attr": np.zeros((5, 13)),
    }
    graph = reader.Graph(raw, g, np.array([-5.0, 0, -5, 0, 0]), {})

    def solve(method, expand, depth, budget, seed):
        budget.charge()
        if seed.endswith("/0"):
            budget.cut = True
            return [State((0, 2), quality=-1, size=8192)], 1
        nodes = list(expand(State(), budget))
        return list(expand(nodes[0], budget)), 1

    monkeypatch.setattr(reader, "solve", solve)
    monkeypatch.setattr(
        reader.jpeg,
        "continuity",
        lambda data: (len(data) if len(data) > 4096 else 0, 0),
    )
    monkeypatch.setattr(reader.jpeg, "edge_costs", lambda data: (0, 0, 0, 0))
    # A weak competing link cannot veto the second header.
    graph.probs[0] = [(0, -0.1), (2, -5.0)]
    records, _, _ = reader.search(graph, tmp_path, "beam", 42, "calls")
    assert records[0]["status"] == "partial"
    assert records[1]["status"] == "complete"


def test_confidence_is_never_independent_verification():
    from phase6.features import FEATURES
    from phase6.reader import decide, load_model

    model = dict(load_model(), threshold=0.95)
    model["weights"] = [30] + [0] * len(FEATURES)
    record = {
        "header": 0,
        "status": "complete",
        "evidence": dict.fromkeys(FEATURES, 0),
        "extents": [[0, 4]],
    }
    result = decide(record, {"decision": "accepted"}, model, None, b"data")
    assert result["study_estimate"] > 0.99 and result["status"] == "review"


@pytest.mark.skipif(not shutil.which("mkntfs"), reason="requires NTFS utilities")
def test_direct_verified_sector_recovery(tmp_path):
    from phase6.catalog import make_index
    from phase6.demo import build
    from phase7.indexed import recover

    image, _, pos, originals = build(tmp_path / "disk")
    ref = tmp_path / "ref.jpg"
    ref.write_bytes(originals[0])
    index = tmp_path / "index"
    index.write_bytes(make_index([ref]))
    full = tmp_path / "full"
    (record,) = recover(image, index, full)["outputs"]
    assert record["status"] == "complete"
    assert (full / record["parts"][0]["name"]).read_bytes() == originals[0]
    data = bytearray(image.read_bytes())
    data[pos[1] + 1] ^= 1
    image.write_bytes(data)
    (record,) = recover(image, index, tmp_path / "damaged")["outputs"]
    assert record["status"] == "partial"
    assert sum(p["bytes"] for p in record["parts"]) == len(originals[0]) - 512
    assert record["parts"][1]["file_offset"] == 3 * 4096 + 512
    assert not list((tmp_path / "damaged").glob("*.jpg"))


def test_catalog_cannot_claim_ambiguous_or_live_clusters(tmp_path):
    from phase6.catalog import Catalog, make_index
    from phase7.indexed import placements

    a = sample(24)
    path = tmp_path / "photo.jpg"
    path.write_bytes(a)
    catalog = Catalog(make_index([path]))
    raw = a[:4096] * 2
    assert not placements(raw, bytes(1), catalog)
    assert not placements(raw, b"\x03", catalog)
    assert list(placements(raw, b"\x01", catalog).values()) == [4096]


def test_nested_app_is_a_separate_origin_advisory():
    from phase6.corroboration import annotate_previews

    child = sample(34)[4096:8192]
    body = bytes(4096 - 6) + child
    raw = b"\xff\xd8\xff\xe1" + (len(body) + 2).to_bytes(2, "big") + body
    outer = {"header": 0, "status": "partial"}
    inner = {
        "header": 4096,
        "extents": [[4096, 4096]],
        "status": "review",
        "warning": False,
    }
    annotate_previews([outer, inner], raw, bytes(1))
    assert inner["possible_preview_of"] == [
        {"header": 0, "marker": "APP1", "file_offset": 4096}
    ]
    assert not inner["warning"] and inner["status"] == "review"
    inner.pop("possible_preview_of")
    annotate_previews([outer, inner], raw, b"\x01")
    assert "possible_preview_of" not in inner


def test_recheck_rejects_relabelled_review():
    from phase7.audit import verify_outcomes

    record = {
        "tool": "baseline",
        "outputs": [{"header": 0, "status": "complete"}],
        "outcomes": [
            {
                "header": 0,
                "status": "complete",
                "exact": False,
                "warning": False,
                "target": True,
                "damaged": True,
            }
        ],
        "counts": {"full": 1, "wrong": 1, "wrong_damaged": 1},
    }
    verify_outcomes(record)
    record["counts"].update(exact=1, wrong=0)
    with pytest.raises(ValueError, match="totals"):
        verify_outcomes(record)


def test_budget_rejects_invalid_numbers():
    from phase5.search import Budget

    for kw in (
        {"calls": True},
        {"calls": 1.5},
        {"seconds": float("nan")},
        {"seconds": float("inf")},
    ):
        with pytest.raises(ValueError):
            Budget(**kw)


def test_strict_raw_reader_keeps_equally_valid_copies_unresolved(tmp_path):
    data = sample(14)
    start = 12 * 512
    tail = data[start:] + bytes((-len(data)) % 512)
    source = tmp_path / "disk"
    source.write_bytes(data[:start] + bytes(512) + tail + bytes(512) + tail)
    raw_run(source, tmp_path / "recovered")
    (record,) = json.loads((tmp_path / "recovered/report.json").read_bytes())["outputs"]
    assert record["status"] == "rejected"
    assert record["plausible_paths"] >= 2 and record["warning"]
