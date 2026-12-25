"""Regression checks for blind graph export, offline labels and portable scores."""

import json
import subprocess
import sys

import pytest

np = pytest.importorskip("numpy")

from benchmark.score import verify_copy
from benchmark.volume import BLOCK, allocated, bitmap, format_volume
from phase4.data import isolated, labels, prepare
from phase4.evaluate import paired, summary
from phase4.fixtures import verify_groups
from phase4.graph import graph
from phase4.reader import recover
from phase4.scoring import neural, ranking
from test_phase1 import sample


@pytest.fixture
def backward(tmp_path):
    img = tmp_path / "test.img"
    format_volume(img)
    bits = bitmap(img)
    raw = bytearray(img.read_bytes())
    places = [i for i in range(32, 500, 5) if not allocated(bits, i)][:3][::-1]
    data = sample()
    assert 2 * BLOCK < len(data) <= 3 * BLOCK
    for i, k in enumerate(places):
        chunk = data[i * BLOCK : (i + 1) * BLOCK]
        raw[k * BLOCK : k * BLOCK + len(chunk)] = chunk
    img.write_bytes(raw)
    return img, places


def test_backward_and_blind(backward, tmp_path):
    image, row = backward
    key = tmp_path / "private"
    key.write_text("secret")
    out = tmp_path / "out"
    out.mkdir()
    cmd = isolated(image, out, key) + [
        sys.executable,
        "-B",
        "-c",
        f"""from pathlib import Path
assert not Path({str(key)!r}).exists()
from phase4.graph import graph
import numpy as np
np.savez_compressed('/out/actions.npz', **graph(Path('/volume.img').read_bytes()))
""",
    ]
    subprocess.run(cmd, check=True)
    before = (out / "actions.npz").read_bytes()
    key.unlink()
    subprocess.run(cmd, check=True)
    assert before == (out / "actions.npz").read_bytes()
    with np.load(out / "actions.npz", allow_pickle=False) as g:
        assert set(g.files) == {
            "attr",
            "x",
            "edges",
            "calls",
            "spans",
            "conflicts",
            "initial",
        }
        y, c = labels(g, [{"clusters": row, "damaged": []}])
        assert c["available"] == c["joins"] == 2
        assert sorted(y[y > 0]) == [1, 1, 2]
        s, t = g["edges"][:, y == 1]
        assert np.all(g["spans"][s, 0] > g["spans"][t, 0])


def test_no_oracle_insertions(backward):
    image, row = backward
    g = graph(image.read_bytes())
    y, c = labels(g, [{"clusters": row, "damaged": [1]}])
    assert c["joins"] == 0 and sorted(y[y > 0]) == [2, 3]
    normal = [{"clusters": row, "damaged": []}]
    y, _ = labels(g, normal)
    g["edges"] = g["edges"][:, y != 1]
    y, c = labels(g, normal)
    assert c["miss_join"] == 2 and sum(y > 0) == 1
    g["edges"] = np.column_stack((g["edges"], g["edges"][:, 0]))
    with pytest.raises(ValueError, match="Duplicate candidate"):
        labels(g, normal)
    g["spans"] = np.vstack((g["spans"], g["spans"][0]))
    with pytest.raises(ValueError, match="Duplicate run"):
        labels(g, normal)


def test_alternate_ranges_cannot_link(backward, monkeypatch):
    img, row = backward
    a = min(row) * BLOCK
    monkeypatch.setattr(
        "phase4.graph.ranges",
        lambda *_: ([(a, 2 * BLOCK), (a, BLOCK), (a + BLOCK, BLOCK)], {}),
    )
    g = graph(img.read_bytes())
    assert g["conflicts"].tolist() == [[0, 1], [0, 2]]
    assert set(map(tuple, g["edges"].T)) == {(0, 0), (1, 1), (2, 2), (1, 2), (2, 1)}


def test_export_is_a_copy(backward, tmp_path):
    img, _ = backward
    out = tmp_path / "result"
    raw = img.read_bytes()
    recover(img, out, "layout", None)
    (item,) = json.loads((out / "report.json").read_text())["outputs"]
    assert item["status"] == "complete"
    data = (out / item["name"]).read_bytes()
    assert data == sample() and raw == img.read_bytes()
    verify_copy(raw, item, data)
    with pytest.raises(FileExistsError):
        recover(img, out, "layout", None)


@pytest.mark.parametrize(
    "change", [{"sha256": "a"}, {"pixel_hash": "a"}, {"dhash": 31}]
)
def test_group_overlap(change):
    a = {"sha256": "a", "pixel_hash": "a", "dhash": 0}
    b = {"sha256": "b", "pixel_hash": "b", "dhash": 63}

    def check():
        verify_groups([{"images": [], "photos": [p]} for p in (a, b)])

    check()
    b.update(change)
    with pytest.raises(ValueError, match="overlap"):
        check()


def test_forbidden_training_partition(tmp_path):
    with pytest.raises(ValueError, match="evaluation"):
        prepare(tmp_path, tmp_path, tmp_path, tmp_path, "fresh")
    with pytest.raises(ValueError, match="fresh cohort"):
        prepare(tmp_path, tmp_path, tmp_path, tmp_path, "train")


def test_stop_competes_with_links():
    g = {"edges": np.array([[0, 0, 1, 1], [0, 1, 1, 0]])}
    c = ranking(g, np.array([0, 1, 3, 0]), np.array([3, 2, 1, 2]))
    assert (c["top1"], c["top5"], c["premature"], c["continued"]) == (0, 1, 1, 1)
    d = summary([{"graph": None, "counts": {"peak_kib": 1, "targets": 1, "intact": 1}}])
    assert d["false_complete_rate"] is None and d["coverage"] == 0


def test_paired_groups_stay_together():
    def group(x, y):
        return [
            {"group": g, "counts": {"exact": v, "intact": 1}}
            for g, v in (("a", x), ("a", y), ("b", 1))
        ]

    diff = paired({"gnn": group(1, 0), "boost": group(0, 1)})["boost"]
    assert diff["groups"] == 2 and diff["ci95"] == [0, 0]


def test_grouped_loss_masks_misses():
    torch = pytest.importorskip("torch")
    pytest.importorskip("torch_geometric")
    pytest.importorskip("sklearn")
    from phase4.train import loss

    logits = torch.zeros(5, requires_grad=True)
    val = loss(logits, torch.tensor([0, 0, 0, 1, 1]), torch.tensor([1, 0, 1, 0, 0]), 2)
    assert val.item() == pytest.approx(np.log(1.5))
    val.backward()
    assert logits.grad[3:].abs().sum() == 0


@pytest.mark.parametrize("depth", [0, 2])
def test_portable_and_permutation_invariant(depth):
    torch = pytest.importorskip("torch")
    pytest.importorskip("torch_geometric")
    pytest.importorskip("sklearn")
    from phase4.train import Ranker

    torch.manual_seed(42)
    model = Ranker(3, 2, depth).eval()
    x = torch.randn(3, 3)
    e = torch.randn(6, 2)
    edges = torch.tensor([[0, 0, 1, 1, 2, 2], [0, 1, 1, 2, 2, 1]])
    with torch.no_grad():
        ref = model(x, e, edges).numpy()
    w = {k: v.numpy() for k, v in model.state_dict().items()}
    w["depth"] = depth
    perm = np.array([1, 2, 0])
    out = neural(x.numpy()[perm], e.numpy(), np.argsort(perm)[edges.numpy()], w)
    np.testing.assert_allclose(out, ref, atol=1e-5)


def test_validation_selection():
    from phase4.freeze import quality

    r = {
        "false_complete_rate": 0.0,
        "wrong": 0,
        "exact": 300,
        "rank_top1": 50,
        "rank_top5": 90,
    }
    assert quality(r) > quality({**r, "rank_top1": 60, "exact": 299})
    assert quality(r) > quality(
        {**r, "false_complete_rate": 0.005, "wrong": 1, "exact": 301}
    )
    for rate in [None, 0.011]:
        with pytest.raises(ValueError, match="error budget"):
            quality({**r, "false_complete_rate": rate})


def test_frozen_models_and_seal(tmp_path, backward):
    from pathlib import Path

    from phase4.evaluate import verify_freeze
    from phase4.reader import predict

    root = Path(__file__).parent / "results/phase4"
    verify_freeze(root, root / "models")
    g = graph(backward[0].read_bytes())
    for method in ["gnn", "mlp", "boost"]:
        values = predict(g, method, root / "models")
        assert len(values) == g["edges"].shape[1] and np.isfinite(values).all()
    (tmp_path / "seal.json").write_text("{}")
    with pytest.raises(ValueError, match="Fresh manifest"):
        verify_freeze(tmp_path, root / "models")
    (tmp_path / "freeze.json").write_bytes((root / "freeze.json").read_bytes())
    models = tmp_path / "models"
    models.mkdir()
    (models / "gnn42.npz").write_bytes(b"changed")
    with pytest.raises(ValueError, match="checkpoints"):
        verify_freeze(root, models)


def test_prefix_evidence_and_cache(backward, tmp_path):
    from phase4.context import enrich
    from phase4.prefix_reader import heuristic
    from phase4.reader import search

    image, row = backward
    raw = image.read_bytes()
    base = graph(raw)
    cache = {}
    g = enrich(base, raw, cache)
    y, _ = labels(g, [{"clusters": row, "damaged": []}])
    assert all(np.array_equal(base[k], g[k]) for k in base)
    assert (g["local"][y == 1, 5] > 0).all()
    # Backward evidence comes only from legal prefixes in the same history.
    assert len(g["to"]) and (y[g["to"][g["message"][:, 0] > 0]] == 1).all()
    fresh = tmp_path / "fresh"
    cached = tmp_path / "cached"
    fresh.mkdir()
    cached.mkdir()
    before = len(cache)
    a, calls = search(raw, g, heuristic(g), fresh)
    b, reuse = search(raw, g, heuristic(g), cached, cache=cache)
    assert a == b and calls > reuse and len(cache) == before
    assert (
        (fresh / a[0]["name"]).read_bytes()
        == (cached / b[0]["name"]).read_bytes()
        == sample()
    )


def test_context_cap_and_no_invented_links(backward, monkeypatch):
    from phase4 import context

    image, _ = backward
    raw = image.read_bytes()
    original = graph(raw)
    monkeypatch.setattr(context, "LIMIT", 1)
    changed = context.enrich(original, raw)
    assert not len(changed["message"])
    assert not changed["local"].any()
    np.testing.assert_array_equal(changed["edges"], original["edges"])


def test_prefix_batched_and_portable(backward):
    torch = pytest.importorskip("torch")
    pytest.importorskip("sklearn")
    pytest.importorskip("torch_geometric")
    from phase4.context import contextual
    from phase4.prefix_score import features, forward
    from phase4.prefix_train import PrefixRanker, batches, convert

    image, row = backward
    g = contextual(image.read_bytes())
    y, _ = labels(g, [{"clusters": row, "damaged": []}])
    f, s, targets, n = next(batches(convert([(g, y), (g, y)])))
    assert n == 2 * len(g["x"]) and s[len(y) :].min() >= len(g["x"])
    assert len(targets) == 2 * len(y)
    for graph_mode in (False, True):
        net = PrefixRanker(graph_mode).eval()
        with torch.no_grad():
            ref = net(*f).numpy()
        w = {k: v.numpy() for k, v in net.state_dict().items()}
        single = forward(features(g), w)
        np.testing.assert_allclose(np.tile(single, 2), ref, atol=1e-5)


def test_prefix_does_not_mutate_old_inputs(backward):
    from phase4.context import enrich
    from phase4.prefix_score import features

    image, _ = backward
    raw = image.read_bytes()
    g = enrich(graph(raw), raw)
    snapshot = {k: v.copy() for k, v in g.items()}
    features(g)
    for k, expected in snapshot.items():
        np.testing.assert_array_equal(g[k], expected)


def test_prefix_uses_only_the_volume(backward, tmp_path):
    image, _ = backward
    key = tmp_path / "secret"
    key.write_bytes(b"label")
    folder = tmp_path / "output"
    folder.mkdir()
    cmd = isolated(image, folder, key) + [
        sys.executable,
        "-B",
        "-m",
        "phase4.context",
        "/volume.img",
    ]
    subprocess.run([*cmd, "/out/a.npz"], check=True)
    key.write_bytes(b"changed")
    subprocess.run([*cmd, "/out/b.npz"], check=True)
    assert (folder / "a.npz").read_bytes() == (folder / "b.npz").read_bytes()


def test_prefix_lock_and_shared_comparison(backward, tmp_path):
    from pathlib import Path

    from phase4.prefix_eval import REFERENCE, verify
    from phase4.prefix_reader import COMPARISON, recover

    models = Path("results/phase41/models")
    verify(models)
    img, _ = backward
    out = tmp_path / "trial"
    recover(img, out, models, REFERENCE, COMPARISON)
    arrays = None
    for method in COMPARISON:
        sub = out / method / img.stem / "files"
        with np.load(sub / "actions.npz", allow_pickle=False) as f:
            g = dict(f)
        assert np.isfinite(g.pop("values")).all()
        if arrays is None:
            arrays = g
        else:
            assert arrays.keys() == g.keys()
            for k, arr in g.items():
                np.testing.assert_array_equal(arr, arrays[k])
        r = json.loads((sub / "report.json").read_text())
        assert r["method"] == method
        assert (sub / r["outputs"][0]["name"]).read_bytes() == sample()


def test_bootstrap_uses_whole_groups():
    from phase4.prefix_report import compare

    def case(group, correct):
        return {
            "group": group,
            "counts": {
                "intact": 2,
                "exact": correct,
                "rank_joins": 2,
                "rank_top1": correct,
                "rank_top5": 2,
            },
        }

    study = {
        "prefix": [case("pets-1", 2), case("pets-1", 0), case("imagenette-2", 1)],
        "local": [case("pets-1", 0), case("pets-1", 2), case("imagenette-2", 1)],
    }
    result = compare(study)["local"]
    assert result["files"]["ci95"] == [0, 0] and result["top1"]["wins_ties_losses"] == [
        0,
        2,
        0,
    ]
    study["local"][0]["counts"]["rank_joins"] = 4
    with pytest.raises(ValueError, match="denominators"):
        compare(study)


def test_first_choice_route_counts_whole_fragmented_file(backward):
    from phase4.prefix_report import route_diagnostic

    image, row = backward
    g = graph(image.read_bytes())
    intact = {"clusters": row, "damaged": []}
    y, _ = labels(g, [intact])
    g["values"] = y.astype(float)
    targets = [
        intact,
        {"clusters": row, "damaged": [1]},
        {"clusters": [40, 41], "damaged": []},
    ]
    assert route_diagnostic(g, targets) == {"fragmented": 1, "every_link_first": 1}
    g["values"][np.flatnonzero(y == 1)[0]] = -1
    assert route_diagnostic(g, targets) == {"fragmented": 1}
