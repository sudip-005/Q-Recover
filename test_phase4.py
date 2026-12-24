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
