"""Phase 3.5 regression tests use only local synthetic data."""

import json
import random

import pytest

from baseline.carve import carve, foreign, guided_extent, scan_offset, split_extent
from benchmark.photos import digest
from benchmark.robust import controlled
from benchmark.robust_run import run
from benchmark.robust_score import evaluate
from benchmark.score import verify_copy
from benchmark.volume import BLOCK, allocated, bitmap, format_volume
from test_phase1 import sample


@pytest.mark.parametrize(
    "fragment",
    [b"\xff\x00", b"\xff\xd0", b"\xff\xd7", b"\xff\xd9junk\xff\x92", b"abc\xff"],
)
def test_valid_scan_sequences(fragment):
    assert not foreign(fragment)


def test_app_payload_not_entropy():
    payload = b"\xff\x99" * 2400
    metadata = b"\xff\xe2" + (len(payload) + 2).to_bytes(2, "big") + payload
    original = sample()
    data = original[:2] + metadata + original[2:]
    assert scan_offset(data) == scan_offset(original) + len(metadata)
    assert list(split_extent(data, 0, BLOCK)) == [(0, data)]
    assert scan_offset(data[:BLOCK]) is None


@pytest.mark.parametrize(
    "gap",
    [b"\xff\x80" * (BLOCK // 2), b"X" * BLOCK, random.Random(33).randbytes(BLOCK)],
)
def test_adjacent_nonzero_gap(tmp_path, gap):
    image = tmp_path / "test.img"
    format_volume(image)
    bits = bitmap(image)
    raw = bytearray(image.read_bytes())
    pos = (
        next(
            n
            for n in range(1, 3000)
            if all(not allocated(bits, i) for i in range(n - 1, n + 9))
        )
        * BLOCK
    )
    photo = sample()
    data = photo[:BLOCK] + gap + photo[BLOCK:]
    raw[pos : pos + len(data)] = data
    image.write_bytes(raw)
    dest = tmp_path / "rec"
    record = carve(image, dest)["outputs"][0]
    assert record["status"] == "complete"
    assert record["extents"] == [[pos, BLOCK], [pos + 2 * BLOCK, len(photo) - BLOCK]]
    assert (dest / record["name"]).read_bytes() == photo
    verify_copy(raw, record, photo)
    assert image.read_bytes() == raw


def test_decoder_backtrack_without_marker(monkeypatch):
    from baseline import carve as module

    data = sample()[:BLOCK] + b"\x03" * BLOCK + b"\x04" * BLOCK
    assert not foreign(data[BLOCK:])
    monkeypatch.setattr(
        module, "continuity", lambda fragment: (-1 if len(fragment) > BLOCK else 0, 0)
    )
    assert list(guided_extent(0, data, BLOCK)) == [
        (0, data[:BLOCK]),
        (2 * BLOCK, data[2 * BLOCK :]),
    ]


def test_nonzero_gap_and_damage_controls(tmp_path):
    template = tmp_path / "base.img"
    format_volume(template)
    data = sample() + random.Random(91).randbytes(6 * BLOCK)
    maps = []
    images = []
    for case in ("clean", "single_gap", "mixed_gaps", "sector", "cluster"):
        target = tmp_path / (case + ".img")
        maps.append(controlled(template, target, case, [data], 456))
        images.append(target.read_bytes())
    assert all(row == maps[0] for row in maps)
    clean = images[0]
    for image in images[1:3]:
        assembled = b"".join(image[n * BLOCK : (n + 1) * BLOCK] for n in maps[0][0])
        assert assembled[: len(data)] == data and image != clean
    for image, limit in zip(images[3:], (512, BLOCK), strict=True):
        first = next(
            i for i, (a, b) in enumerate(zip(clean, image, strict=True)) if a != b
        )
        end = first // limit * limit + limit
        assert clean[end:] == image[end:]


def test_heldout_not_runnable(tmp_path):
    with pytest.raises(ValueError, match="Unavailable split"):
        run(tmp_path, tmp_path / "output", "reserve", 1)


def test_churn_and_seal(tmp_path):
    from benchmark.churn import workload

    root = tmp_path / "fixtures"
    keys = root / "private"
    keys.mkdir(parents=True)
    photo = sample()
    path = keys / (digest(photo) + ".jpg")
    path.write_bytes(photo)
    image = tmp_path / "volume.img"
    format_volume(image)
    maps = workload(image, [path] * 10, 11)
    assert len(maps) == 10
    assert len({i for row in maps for i in row}) == sum(map(len, maps))
    (root / "seal.json").write_text(json.dumps({"pets-0.json": "changed"}))
    (keys / "pets-0.json").write_text("{}")
    with pytest.raises(ValueError, match="Manifest changed"):
        evaluate(root, tmp_path / "out", "pets")
