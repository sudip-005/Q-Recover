"""Frozen confidence study and read-only integrated reader."""

import base64
import csv
import json
import math
import re

import numpy as np
import pytest

from benchmark.volume import format_volume
from phase6.demo import demo
from phase6.features import FEATURES
from phase6.model import accepted, choose_cut, estimate, matrix, train
from phase6.reader import check_bytes, decide, inventory, recover, sha
from phase6.report import metrics
from phase6.runtime import FROZEN, load_model
from phase6.train import ROOT, data, distinct, read, select_model


def test_end_to_end(tmp_path):
    out = tmp_path / "demo"
    report = demo(out)
    folder = out / "checked"
    raw = (out / "example.img").read_bytes()
    assert sha(raw) == report["source_sha256"]
    assert report["counts"] == {"complete": 1, "partial": 1, "rejected": 1, "review": 0}
    assert (folder.stat().st_mode & 0o077) == 0
    assert json.loads((folder / "report.json").read_bytes()) == report
    review = json.loads((out / "review/report.json").read_bytes())
    assert review["threshold"] is None and review["counts"]["complete"] == 0
    assert not list((out / "review/complete").iterdir())
    assert len(list((out / "review/review").glob("*.candidate"))) == 2
    assert not list((folder / "review").iterdir())
    assert not list(folder.glob("*.jpg"))
    for r in report["outputs"]:
        if r["status"] == "rejected":
            assert "name" not in r and not r["extents"]
            assert len(r["attempted_extents"]) == 2
            continue
        file = (folder / r["name"]).read_bytes()
        assert sha(file) == r["sha256"]
        assert file == b"".join(raw[a : a + n] for a, n in r["extents"])
    html = (out / "Q_Recover_Phase6_Demo.html").read_text()
    info = json.loads(re.search(r"const study=(.*);\n", html)[1])
    assert json.loads(base64.b64decode(info["json"].split(",")[1])) == report
    for row in info["outputs"]:
        if row["status"] == "rejected":
            assert not ({"preview", "download"} & row.keys())
        else:
            assert (
                base64.b64decode(row["download"].split(",")[1])
                == (folder / row["name"]).read_bytes()
            )
    with pytest.raises(FileExistsError):
        recover(out / "example.img", folder)


def test_empty_volume(tmp_path):
    image = tmp_path / "empty.img"
    format_volume(image)
    image.chmod(0o400)
    report = recover(image, tmp_path / "out")
    assert report["outputs"] == []
    assert (tmp_path / "out/index.html").is_file()


@pytest.mark.parametrize(
    "line", ["", "x" * 64, "a" * 63, "f" * 64 + " name", "f" * 64 + "\n\n"]
)
def test_invalid_inventory(tmp_path, line):
    path = tmp_path / "list"
    path.write_text(line)
    with pytest.raises(ValueError):
        inventory(path)


def test_cannot_promote_partial_or_veto():
    model = load_model()
    payload = b"header"
    row = {"status": "partial", "extents": [[0, 6]], "header": 0}
    log = {"decision": "competing_header"}
    known = {sha(payload)}
    assert decide(row, log, model, known, payload)["status"] == "partial"
    veto = dict(row, status="rejected", extents=[])
    assert decide(veto, log, model, known, None)["status"] == "rejected"
    with pytest.raises(ValueError):
        decide(veto, log, model, known, payload)


def test_source_copy_overlap_and_allocations():
    record = {"header": 0, "extents": [[0, 1]]}
    used = set()
    check_bytes(b"a", b"\0", record, b"a", used)
    with pytest.raises(ValueError, match="Reused"):
        check_bytes(b"a", b"\0", record, b"a", used)
    with pytest.raises(ValueError, match="allocated"):
        check_bytes(b"a", b"\1", record, b"a", set())
    with pytest.raises(ValueError, match="reproduce"):
        check_bytes(b"a", b"\0", record, b"b", set())


def test_frozen_policy_and_no_identifier_leak(tmp_path):
    bad = tmp_path / "policy.json"
    bad.write_bytes(FROZEN.read_bytes() + b" ")
    with pytest.raises(ValueError, match="Changed"):
        load_model(bad)
    model = load_model()
    assert model["threshold"] is None and model["penalty"] is None
    fields = dict.fromkeys(FEATURES, 0.0)
    x = matrix([fields, dict.fromkeys(FEATURES, 1.0)])
    assert np.allclose(estimate(model, x), model["prior"])
    for extra in ({"header": 10}, {"case": 1}, {"path_cost": math.nan}):
        with pytest.raises(ValueError):
            matrix([fields | extra])
    example = {"features": fields, "header": 7, "exact": True}
    a, _, _ = data(
        [{"group": "g", "candidates": [example, dict(example, header=0, exact=False)]}]
    )
    assert np.array_equal(a[0], a[1])


def test_threshold_support_and_boundary():
    p = np.full(100, 0.95)
    y = np.ones(100)
    g = np.arange(100) % 8
    y[0] = 0
    assert choose_cut(p, y, g)[0] == 0.95
    assert choose_cut(p, y, g % 7)[0] is None
    assert choose_cut(p[1:50], y[1:50], g[1:50])[0] is None
    y[1] = 0
    assert choose_cut(p, y, g)[0] is None
    p[2:] = 0.98
    assert choose_cut(p, y, g)[0] == 0.96
    assert accepted(0.95, 0.95) and not accepted(1, None)
    with pytest.raises(ValueError):
        accepted(math.nan, 0.95)


def test_group_selection_and_single_class_failure():
    x = np.zeros((48, len(FEATURES)))
    y = np.arange(48) % 2
    groups = np.array([f"fit-pets-{10 * (i // 2)}" for i in range(48)])
    model, cv = select_model(x, y, groups)
    assert len(cv) == 3 and model["penalty"] is None
    with pytest.raises(ValueError, match="Both exact"):
        train(x, y * 0, 10)
    x[:, 0] = y
    model, _ = select_model(x, y, groups)
    assert model["penalty"] is not None
    assert estimate(model, x)[1] > estimate(model, x)[0]


def test_study_integrity(tmp_path):
    rows = [{"graph": "same", "image": i} for i in range(2)]
    with pytest.raises(ValueError, match="Repeated"):
        distinct(rows)
    idx = {"arm": "fit", "seal": load_model()["seal"], "records": {}}
    (tmp_path / "index.json").write_text(json.dumps(idx))
    with pytest.raises(ValueError, match="Incomplete"):
        read(tmp_path, "fit", ROOT / "seal.json")
    with pytest.raises(ValueError, match="cohort"):
        read(tmp_path, "test", ROOT / "seal.json")
    counts = metrics([{"candidates": [], "counts": {"targets": 1}}], load_model())
    assert counts["error_rate"] is None and counts["coverage"] == 0


def test_public_totals():
    with (ROOT / "trial/metrics.csv").open() as f:
        rows = [r for r in csv.DictReader(f) if r["arm"] == "test"]
    with (ROOT / "trial/test_groups.csv").open() as f:
        groups = list(csv.DictReader(f))
    total = rows[0]
    assert total["subset"] == "all" and len(groups) == 16
    for field in (
        "targets",
        "intact",
        "damaged",
        "exact",
        "wrong",
        "partial",
        "no_export",
        "review",
        "accepted",
        "errors",
    ):
        assert (
            int(total[field])
            == sum(int(r[field]) for r in rows[1:6])
            == sum(int(r[field]) for r in groups)
        )
    assert total["error_rate"] == "" and int(total["accepted"]) == 0
    paired = json.loads((ROOT / "trial/paired.json").read_text())
    assert paired["paired_wrong_to_exact"] == int(rows[5]["wrong"]) == 62


def test_index_cannot_leave_observation_folder(tmp_path):
    idx = {"arm": "fit", "seal": load_model()["seal"], "records": {"../bad": "ignored"}}
    (tmp_path / "index.json").write_text(json.dumps(idx))
    with pytest.raises(ValueError, match="record name"):
        read(tmp_path, "fit", ROOT / "seal.json")


def test_changed_source_aborts_export(tmp_path, monkeypatch):
    from phase6 import reader

    image = tmp_path / "source.img"
    image.write_bytes(b"after")

    def changed_image(*args):
        return {"source_sha256": sha(b"before")}

    monkeypatch.setattr(reader, "observe", changed_image)
    out = tmp_path / "out"
    with pytest.raises(ValueError, match="Source changed"):
        recover(image, out)
    assert not list(out.iterdir())


def test_restore_only_injected_bits(tmp_path):
    from phase6.counter import restore

    keys = tmp_path / "keys"
    keys.mkdir()
    block = 4096
    photos = []
    targets = []
    source = tmp_path / "stress.img"
    clean = b""
    for i in range(6):
        ref = bytes([i]) * block * 2
        (keys / (sha(ref) + ".jpg")).write_bytes(ref)
        photos.append({"sha256": sha(ref)})
        targets.append({"clusters": [2 * i, 2 * i + 1], "damaged": [1]})
        clean += ref
    raw = bytearray(clean)
    for i in range(6):
        raw[(2 * i + 1) * block] ^= 1
    source.write_bytes(raw)
    entry = {"image_sha256": sha(raw), "targets": targets}
    item = ("test", source, keys, photos, entry)
    folder = tmp_path / "copy"
    folder.mkdir()
    control, victims = restore(item, folder)
    assert control[1].read_bytes() == clean and len(victims) == 6
    assert source.read_bytes() == raw and all(t["damaged"] == [1] for t in targets)
    assert all(not t["damaged"] for t in control[-1]["targets"])
    raw[block] ^= 2
    source.write_bytes(raw)
    entry["image_sha256"] = sha(raw)
    with pytest.raises(ValueError, match="one changed bit"):
        restore(item, folder)
