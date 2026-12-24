"""Offline tests for the C probe, blind carving, comparison and evaluator."""

import json
import random

import pytest
from PIL import Image

from baseline.carve import carve, continuity, proximity, search, segments, shortlist
from benchmark.compare import run
from benchmark.pilot import generate
from benchmark.score import evaluate, joins, ratio, score_outputs, verify_copy
from benchmark.volume import BLOCK, format_volume
from test_phase1 import sample


def test_no_manufactured_eoi():
    data = sample()
    assert continuity(data[:-2])[0] == 0
    assert continuity(data[:-1])[0] == 0
    assert continuity(data + b"slack")[0] == len(data)
    assert continuity(sample(True))[0] == -1
    assert continuity(b"bad jpeg")[0] == -1


def test_nested_marker_and_truncated_marker():
    data = sample()
    app = b"\xff\xe1\x00\x06\xff\xd8\xff\xd9"
    full = data[:2] + app + data[2:]
    assert continuity(full)[0] == len(full)
    assert continuity(full[:7])[0] == 0


def test_cluster_boundaries():
    jpg = b"\xff\xd8\xffa"
    raw = jpg + b"1234" + jpg + b"hide" + bytes(4) + b"tail"
    assert dict(segments(raw, b"\x08", 4)) == {0: jpg + b"1234", 8: jpg, 20: b"tail"}


def test_pool_excludes_self_and_headers():
    runs = {i: b"fragment" for i in range(100)}
    runs[55] = b"\xff\xd8\xff"
    pool = shortlist(runs)
    assert len(pool[50]) == 24
    assert {50, 55, 41, 68}.isdisjoint(pool[50])
    assert proximity(4, 8, 12, 16, 4) > proximity(4, 8, 16, 20, 4)


def test_missing_and_unreachable_edges():
    assert list(joins([2, 3, 9, 10, 4, 5, 20, 21], [2, 3])) == [(4 * BLOCK, 20 * BLOCK)]
    assert ratio(0, 0) is None


def test_tied_endings_abstain():
    data = sample()
    runs = {0: data[:BLOCK], 2 * BLOCK: data[BLOCK:], 4 * BLOCK: data[BLOCK:]}
    pool = shortlist(runs)
    assert search(0, runs, pool, BLOCK, set()) == ((0,), 0)
    assert search(0, runs, pool, BLOCK, {2 * BLOCK}) == ((0, 4 * BLOCK), len(data))


def test_bad_provenance_and_false_complete(tmp_path):
    data = sample()
    (tmp_path / "x.jpg").write_bytes(data)
    item = {
        "header": 0,
        "name": "x.jpg",
        "extents": [[0, len(data)]],
        "status": "complete",
    }
    with pytest.raises(ValueError, match="reproduce"):
        verify_copy(bytes(len(data)), item, data)
    result = score_outputs(data, tmp_path, [item], {0: data}, True)
    assert result["wrong"] == 1 and not result["exact"]


def test_full_comparison(tmp_path):
    root = tmp_path / "pilot"
    inputs = root / "inputs" / "train"
    keys = root / "private"
    inputs.mkdir(parents=True)
    keys.mkdir()
    pixels = random.Random(63).randbytes(192 * 192 * 3)
    original = keys / "sample.jpg"
    Image.frombytes("RGB", (192, 192), pixels).save(original, quality=94)
    data = original.read_bytes()
    from hashlib import sha256

    sha = sha256(data).hexdigest()
    path = keys / (sha + ".jpg")
    original.rename(path)
    template = keys / "empty.img"
    format_volume(template)
    entries = []
    for i, case in enumerate(("ordinary", "two", "missing")):
        name = f"{i}.img"
        item = generate(template, inputs / name, case, [path], 2)
        entries.append({"name": name, **item})
    group = {"photos": [{"sha256": sha}], "images": entries, "split": "train"}
    (keys / "manifest.json").write_text(json.dumps({"groups": [group]}))
    dest = tmp_path / "out"
    run(root, dest, "train")
    report = evaluate(root, dest, "train")
    assert report["ordinary"]["photorec"]["exact"] == 1
    assert report["all"]["baseline"]["exact"] == 2
    assert report["two"]["shortlist_recall"] == 1
    assert report["missing"]["baseline"]["partial"] == 1
    assert report["missing"]["baseline"]["wrong"] == 0
    assert (dest / "1" / "qrecover" / "report.json").is_file()
    with pytest.raises(FileExistsError):
        carve(inputs / "1.img", dest)
    with (inputs / "0.img").open("r+b") as stream:
        stream.write(b"bad")
    with pytest.raises(ValueError, match="Mismatched"):
        evaluate(root, dest, "train")
