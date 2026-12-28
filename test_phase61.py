"""Regression tests for the independent warning screen and indexed ranges."""

import base64
import json
import random
import re

import numpy as np
import pytest

from baseline.carve import random_residue
from benchmark.volume import BLOCK
from phase6.audit61 import cutoff
from phase6.catalog import STEP, Catalog, clip, make_index, salvage, sha
from phase6.demo import sample
from phase6.demo_blocks import demo
from phase6.metadata import locate, suspect_clusters
from phase6.model import choose_cut
from phase6.reader import decide, recover
from phase6.runtime import load_model
from phase6.screen import plane_scores, screen
from phase6.warning import LOCK, warning_limit


def catalog(tmp_path, *blobs):
    paths = []
    for i, data in enumerate(blobs):
        path = tmp_path / f"{i}.jpg"
        path.write_bytes(data)
        paths.append(path)
    return Catalog(make_index(paths))


def flip(data, *pos):
    b = bytearray(data)
    for i in pos:
        b[i] ^= 1
    return bytes(b)


def test_disjoint_outputs_and_demo_downloads(tmp_path):
    folder = tmp_path / "demo"
    report = demo(folder)
    assert report["counts"] == {"complete": 1, "rejected": 1, "partial": 2, "review": 0}
    html = (folder / "Q_Recover_Phase61_Demo.html").read_text()
    info = json.loads(re.search(r"const study=(.*);\n", html)[1])
    row = next(row for row in info["outputs"] if "parts" in row)
    assert "name" not in row and row["status"] == "partial" and "preview" not in row
    assert row["extents"] == []
    raw = (folder / "example.img").read_bytes()
    for part in row["parts"]:
        data = base64.b64decode(part["download"].split(",")[1])
        assert sha(data) == part["sha256"]
        assert data == b"".join(raw[i : i + n] for i, n in part["extents"])
    assert row["parts"][1]["file_offset"] == sum(row["gaps"][0])
    with pytest.raises(ValueError, match="one reference"):
        recover(
            folder / "example.img",
            folder / "new",
            folder / "blocks.json",
            block_index=folder / "blocks.json",
        )
    assert not (folder / "new").exists()


@pytest.mark.parametrize("offsets", [(0,), (STEP - 1, STEP), (4095, 4096), (-1,)])
def test_gap_crossing_and_short_tail(tmp_path, offsets):
    clean = sample(7)
    damaged = flip(clean, *offsets)
    index = catalog(tmp_path, clean)
    assert index.match(clean) == ("exact", [])
    kind, gaps = index.match(damaged)
    assert kind == "localized"
    spans = [[0, BLOCK], [BLOCK * 3, len(clean) - BLOCK]]
    parts = salvage(damaged, spans, 0, gaps)
    start, n = gaps[0]
    assert all(start <= i % len(clean) < start + n for i in offsets)
    assert sum(p["bytes"] for p in parts) == len(clean) - n
    for p in parts:
        a = p["file_offset"]
        assert p["sha256"] == sha(clean[a : a + p["bytes"]])
        assert a + p["bytes"] <= start or a >= start + n


def test_no_mixed_references_or_distant_damage(tmp_path):
    data = sample(1)
    another = flip(data, 11)
    index = catalog(tmp_path, data, another)
    assert index.match(flip(data, 12)) == ("unmatched", [])
    assert index.match(flip(data, 3, 3 * STEP)) == ("unmatched", [])
    with pytest.raises(ValueError):
        clip([[0, 10]], 5, 10)


def test_contradictory_index_and_duplicates(tmp_path):
    data = sample(4)
    obj = json.loads(make_temp_index(tmp_path, data))
    obj["files"][sha(data)][1][0] = "0" * 64
    with pytest.raises(ValueError, match="contradicts"):
        Catalog(json.dumps(obj).encode()).match(data)
    with pytest.raises(ValueError, match="Repeated"):
        Catalog(b'{"files":{},"files":{}}')


def make_temp_index(tmp_path, data):
    p = tmp_path / "index_input.jpg"
    p.write_bytes(data)
    return make_index([p])


def test_unverified_prefix_never_passes_index(tmp_path):
    data = sample(3)
    index = catalog(tmp_path, data)
    record = {"status": "partial", "header": 0, "extents": [[0, BLOCK]]}
    log = {"decision": "competing_header"}
    for payload, status in (
        (data[:BLOCK], "partial"),
        (flip(data[:BLOCK], 99), "rejected"),
    ):
        row = decide(record, log, load_model(), index, payload)
        assert row["status"] == status
        assert bool(row.get("extents")) == (status == "partial")


def test_blind_screen_and_warning_lock(tmp_path):
    plane = np.full((96, 128), 135, dtype=np.uint8)
    assert max(z[0] for z in plane_scores(plane, 1, 1, True)) == 0
    plane[48:] += 30
    assert max(plane_scores(plane, 1, 1, True))[1] == "row"
    assert screen(sample(3))["score"] >= 0
    assert warning_limit() > 0
    path = tmp_path / "lock"
    path.write_bytes(LOCK.read_bytes() + b" ")
    with pytest.raises(ValueError, match="Changed"):
        warning_limit(path)


def test_calibrate_control_tail_only():
    def row(k, value):
        return {
            "case": k,
            "complete": [{"exact": ok, "screen": {"score": x}} for ok, x in value],
        }

    data = [
        row("clean", [(True, x) for x in range(100)] + [(False, 1000000)]),
        row("single", [(True, 100000)]),
    ]
    assert cutoff(data) == (98, 100)
    with pytest.raises(ValueError, match="Insufficient"):
        cutoff(data[1:])
    with pytest.raises(ValueError, match="Invalid"):
        choose_cut([1.0, 1.0], [1.0, float("nan")], ["a", "b"])


@pytest.mark.parametrize("marker", [0xE1, 0xEF, 0xFE])
def test_metadata_only_from_unclaimed_unique_clusters(tmp_path, marker):
    rng = random.Random(marker)
    original = sample(3)
    segment = (BLOCK * 3 - 4).to_bytes(2, "big") + rng.randbytes(3 * BLOCK - 6)
    data = original[:2] + bytes([255, marker]) + segment + original[2:]
    cataloged = catalog(tmp_path, data)
    while True:
        unrelated = rng.randbytes(BLOCK)
        if random_residue(unrelated):
            break
    wrong = data[:BLOCK] + unrelated + data[2 * BLOCK :]
    mid = data[BLOCK : 2 * BLOCK]
    raw = data[:BLOCK] + mid + unrelated + data[2 * BLOCK :]
    spans = [[0, BLOCK], [2 * BLOCK, BLOCK], [3 * BLOCK, len(data) - 2 * BLOCK]]
    # Ensure a separate run fully inside opaque metadata.
    raw = raw[: 3 * BLOCK] + bytes(BLOCK) + raw[3 * BLOCK :]
    spans[-1][0] += BLOCK
    record = {"extents": spans}
    assert suspect_clusters(wrong, spans) == [BLOCK]
    bits = bytes(8)
    found = locate(wrong, record, [BLOCK], cataloged, raw, bits, {0, 2})
    assert found and found[1] == data and found[0][0] == [0, 2 * BLOCK]
    assert locate(wrong, record, [BLOCK], cataloged, raw, bits, {0, 1, 2}) is None
    assert (
        locate(wrong, record, [BLOCK], cataloged, raw, b"\x02" + bits, {0, 2}) is None
    )
    duplicate = raw + bytes(-len(raw) % BLOCK) + mid
    assert locate(wrong, record, [BLOCK], cataloged, duplicate, bits, {0, 2}) is None
