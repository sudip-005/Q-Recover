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


def test_recheck_trimmed_bytes(monkeypatch):
    from baseline import carve as module

    data = sample()
    seen = []

    def requires_slack(raw, size, seam):
        seen.append(size)
        return len(data) if size > len(data) else -1

    monkeypatch.setattr(module, "_probe", requires_slack)
    assert continuity(data + b"slack")[0] == -1
    assert seen == [len(data) + 5, len(data)]


@pytest.mark.parametrize("stripes,expected", [(1, 1), (2, 0)])
def test_border_vs_repeated_breaks(stripes, expected):
    from io import BytesIO

    from baseline.carve import finalists

    image = Image.new("RGB", (40, 40), "black")
    image.paste("white", (0, 8, 40, 40 if stripes == 1 else 24))
    buf = BytesIO()
    image.save(buf, "JPEG", quality=96)
    data = buf.getvalue()
    runs = {0: data[:512], 1024: data[512:]}
    assert continuity(data)[0] == len(data)
    choices = list(finalists({(0, 1024): len(data)}, runs, shortlist(runs), 512))
    assert len(choices) == expected


def test_adjacent_swaps_respect_pool(monkeypatch):
    from baseline import carve as module

    runs = {i: bytes([i]) for i in range(4)}
    pool = {0: [1, 2], 1: [2, 3], 2: [1, 3], 3: []}
    monkeypatch.setattr(module, "continuity", lambda data: (len(data), 0))
    monkeypatch.setattr(
        module,
        "edge_costs",
        lambda data: (0, 0, 0, 0) if data[1] == 2 else (30, 15, 0, 30),
    )
    original = {(0, 1, 2, 3): 4}
    candidates = list(module.finalists(original, runs, pool, 1))
    assert len(candidates) == 2
    assert max(candidates)[1] == (0, 2, 1, 3)
    pool[2].remove(1)
    assert [r[1] for r in module.finalists(original, runs, pool, 1)] == [(0, 1, 2, 3)]


def test_second_pass_recovers_after_conflict(tmp_path, monkeypatch):
    from baseline import carve as module

    image = tmp_path / "fixture.img"
    format_volume(image)
    data = sample()
    runs = {0: data[:BLOCK], 4 * BLOCK: data, 8 * BLOCK: data[BLOCK:]}
    monkeypatch.setattr(module, "segments", lambda *args: runs.items())

    def mocked_search(head, runs, pool, block, used):
        if head == 4 * BLOCK:
            return (head,), len(data)
        if 4 * BLOCK not in used:
            return (head,), 0
        return (head, 8 * BLOCK), len(data)

    monkeypatch.setattr(module, "search", mocked_search)
    out = tmp_path / "files"
    result = carve(image, out)
    assert [item["status"] for item in result["outputs"]] == ["complete", "complete"]
    assert (out / result["outputs"][0]["name"]).read_bytes() == data


def test_long_jump_retry(tmp_path):
    from benchmark.volume import allocated, bitmap

    image = tmp_path / "long.img"
    format_volume(image)
    raw = bytearray(image.read_bytes())
    bits = bitmap(image)
    start = (
        next(
            i
            for i in range(1, len(raw) // BLOCK - 42)
            if all(not allocated(bits, n) for n in range(i - 1, i + 41))
        )
        * BLOCK
    )
    original = sample()
    raw[start : start + BLOCK] = original[:BLOCK]
    # Sixteen unallocated but unusable runs precede the real continuation.
    for i in range(1, 17):
        p = start + i * 2 * BLOCK
        raw[p : p + BLOCK] = b"\xff\xd9" + bytes(BLOCK - 2)
    end = start + 34 * BLOCK
    raw[end : end + len(original) - BLOCK] = original[BLOCK:]
    image.write_bytes(raw)
    output = tmp_path / "out"
    report = carve(image, output)
    assert end not in report["pool"][start]
    assert end in report["retry_pool"][start]
    assert report["retried"] == [start]
    assert len(report["outputs"]) == 1
    assert (output / report["outputs"][0]["name"]).read_bytes() == original
    assert image.read_bytes() == raw


def test_stress_layout():
    from benchmark.layouts import layout, verify_map
    from benchmark.volume import SIZE

    bits = bytes(SIZE // BLOCK // 8)
    lengths = [BLOCK * 19] * 15
    rows = layout("shuffled", lengths, bits, 2026)
    verify_map(rows, lengths, bits)
    assert rows == layout("shuffled", lengths, bits, 2026)
    assert rows != layout("shuffled", lengths, bits, 2027)
    assert (
        len({next(i for i, n in enumerate(row) if n != row[0] + i) for row in rows}) > 1
    )
    assert all(len(list(joins(row, []))) == 3 for row in rows)
