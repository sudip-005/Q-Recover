"""Regression tests for the Phase 3.5 follow-up. No external photos needed."""

import io
import random

import pytest
from PIL import Image

from baseline.carve import (
    continuity,
    finalists,
    metadata_extents,
    search,
    shortlist,
    split_extent,
)
from benchmark.followup import exclusions
from benchmark.robust import controlled
from benchmark.volume import BLOCK, format_volume
from test_phase1 import sample


@pytest.mark.parametrize("coefficient", [0, 1], ids=["dc", "ac"])
def test_reject_impossible_samples_before_clipping(coefficient):
    photo = Image.new("L", (8, 8), 255)
    if coefficient:
        photo.paste(0, (0, 0, 4, 8))
    buf = io.BytesIO()
    photo.save(buf, "JPEG", quality=100)
    valid = buf.getvalue()
    assert continuity(valid)[0] == len(valid)
    # Amplify one coefficient through its quantizer. The stream still
    # decodes in Pillow, which silently clips the impossible samples.
    data = bytearray(valid)
    start = data.index(b"\xff\xdb") + 5
    data[start + coefficient] = 3
    with Image.open(io.BytesIO(data)) as decoded:
        decoded.load()
    assert continuity(bytes(data))[0] == -1


def test_patterned_photo_keeps_real_edges():
    photo = Image.new("L", (192, 192))
    for y in range(photo.height):
        value = 128 + (32 if y // 8 % 2 else -32) + (32 if y % 2 else -32)
        photo.paste(value, (0, y, photo.width, y + 1))
    buf = io.BytesIO()
    photo.save(buf, "JPEG", quality=98)
    data = buf.getvalue()
    runs = {0: data[:512], 1024: data[512:]}
    assert continuity(data)[0] == len(data)
    assert list(finalists({(0, 1024): len(data)}, runs, shortlist(runs), 512))


def test_adjacent_tails_and_split_marker():
    a = b"x" * (BLOCK - 1) + b"\xff"
    b = b"\xd9" + bytes(BLOCK - 1)
    c = b"\x82" * BLOCK
    assert list(split_extent(a + b + c, 0, BLOCK)) == [(0, a + b), (2 * BLOCK, c)]


def test_metadata_keeps_text_and_detects_random_residue():
    text = b" " * BLOCK
    noise = random.Random(36).randbytes(BLOCK)
    header = sample()[:BLOCK]
    assert list(metadata_extents(header + noise + text, b"\0", BLOCK)) == [
        (0, header),
        (2 * BLOCK, text),
    ]


def test_wider_search_can_recover_backward_continuation():
    photo = sample()
    head = 22 * BLOCK
    runs = {0: photo[BLOCK:], head: photo[:BLOCK]}
    for i in range(1, 10):
        runs[2 * i * BLOCK] = b"\xff\xd9" + bytes(BLOCK - 2)
    assert search(head, runs, shortlist(runs), BLOCK, set())[1] == 0
    path, size = search(head, runs, shortlist(runs, 32, 32), BLOCK, set(), width=24)
    assert path == (head, 0) and size == len(photo)


def test_interleaved_residue_preserves_every_target(tmp_path):
    template = tmp_path / "blank.img"
    format_volume(template)
    photos = [random.Random(i).randbytes(6 * BLOCK) for i in range(5)]
    new = tmp_path / "new.img"
    maps = controlled(template, new, "mixed_shuffle", photos, 3)
    assert maps == controlled(template, tmp_path / "control.img", "shuffled", photos, 3)
    raw = new.read_bytes()
    occupied = {n for row in maps for n in row}
    assert all(
        any(raw[n * BLOCK : (n + 1) * BLOCK])
        for n in range(min(occupied), max(occupied))
    )
    for row, data in zip(maps, photos, strict=True):
        assert b"".join(raw[n * BLOCK : (n + 1) * BLOCK] for n in row) == data


def test_followup_requires_verified_exclusions(tmp_path):
    (tmp_path / "private").mkdir()
    (tmp_path / "seal.json").write_text('{"pets-0.json":"invalid"}')
    (tmp_path / "private" / "pets-0.json").write_text("{}")
    with pytest.raises(ValueError, match="manifest changed"):
        exclusions(tmp_path)


def test_corrupt_photoshop_thumbnail_invalidates_complete_claim():
    photo = sample()
    thumb = photo
    meta = (1).to_bytes(4, "big") + bytes(16) + len(thumb).to_bytes(4, "big") + bytes(4)
    item = meta + thumb
    resource = (
        b"Photoshop 3.0\0"
        + b"8BIM\x04\x0c\0\0"
        + len(item).to_bytes(4, "big")
        + item
        + bytes(len(item) % 2)
    )
    segment = b"\xff\xed" + (len(resource) + 2).to_bytes(2, "big") + resource
    jpeg = photo[:2] + segment + photo[2:]
    assert continuity(jpeg)[0] == len(jpeg)
    bad = bytearray(jpeg)
    pos = jpeg.index(thumb) + len(thumb) - 2
    bad[pos : pos + 2] = bytes(2)
    # The primary image still opens, even though the thumbnail has no EOI.
    with Image.open(io.BytesIO(bad)) as decoded:
        decoded.load()
    assert continuity(bytes(bad))[0] == -1


def test_metadata_does_not_confuse_xmp_padding_and_text_records():
    tail = b"/x:xmpmeta>\n".ljust(BLOCK, b" ")
    log = (b"record 1930\n" * BLOCK)[:BLOCK]
    assert list(metadata_extents(tail + log + tail, bytes(1), BLOCK)) == [
        (0, tail),
        (2 * BLOCK, tail),
    ]


def test_late_backward_conflict():
    from baseline.carve import backward_conflict

    assert backward_conflict((10, 60, 20), {10, 30})
    assert not backward_conflict((10, 60, 20), {10})
    assert not backward_conflict((10, 20, 60), {10, 30})
    assert not backward_conflict((40, 10, 20), {40, 50})


def test_late_conflict_keeps_partial(tmp_path, monkeypatch):
    from baseline import carve as module

    image = tmp_path / "fixture.img"
    format_volume(image)
    data = sample()
    k = 4 * BLOCK
    runs = {0: data[:BLOCK], k: data[:BLOCK], 2 * k: data[BLOCK:]}
    monkeypatch.setattr(module, "segments", lambda *args: runs.items())

    def proposal(head, runs, pool, block, used, **kw):
        if head == 0 and kw:
            return (0, 2 * k, k // 2), len(data)
        return (head,), 0

    runs[k // 2] = b"tail"
    monkeypatch.setattr(module, "search", proposal)
    out = tmp_path / "out"
    report = module.carve(image, out)
    assert report["withheld_conflicts"] == [0]
    assert all(r["status"] == "partial" for r in report["outputs"])
    assert report["outputs"][0]["extents"] == [[0, BLOCK]]


def test_unfinished_header_does_not_hide_another_files_tail():
    # A partial APP1 followed by log residue and another photo's scan.
    prefix = (b"\xff\xd8\xff\xe1\xfe\x00").ljust(BLOCK, b"\x02")
    log = (b"request received\n" * BLOCK)[:BLOCK]
    tail = b"\x83" * BLOCK
    assert list(split_extent(prefix + log + tail, 0, BLOCK)) == [
        (0, prefix),
        (2 * BLOCK, tail),
    ]


def test_single_cliff_and_small_texture_changes(monkeypatch):
    from baseline import carve as module

    monkeypatch.setattr(module, "edge_costs", lambda data: (42, 7, 5, 42))
    runs = {0: b"first", 1024: b"second"}
    assert list(finalists({(0, 1024): 11}, runs, shortlist(runs), 512))
    monkeypatch.setattr(module, "edge_costs", lambda data: (42, 41, 5, 42))
    assert not list(finalists({(0, 1024): 11}, runs, shortlist(runs), 512))


@pytest.mark.parametrize("offset", [0, 31, 255, 1023, 2047])
def test_random_gap_with_false_end_marker(tmp_path, offset):
    from baseline.carve import carve
    from benchmark.score import verify_copy
    from benchmark.volume import allocated, bitmap

    image = tmp_path / "decoy.img"
    format_volume(image)
    bits = bitmap(image)
    raw = bytearray(image.read_bytes())
    start = (
        next(
            i
            for i in range(1, 3000)
            if all(not allocated(bits, c) for c in range(i - 1, i + 7))
        )
        * BLOCK
    )
    photo = sample()
    noise = bytearray(random.Random(765).randbytes(BLOCK))
    # The decoy must be the first marker, regardless of the random seed.
    noise[:offset] = noise[:offset].replace(b"\xff", b"\x83")
    noise[offset : offset + 2] = b"\xff\xd9"
    packed = (
        photo[:BLOCK]
        + bytes(BLOCK)
        + photo[BLOCK : 2 * BLOCK]
        + noise
        + photo[2 * BLOCK :]
    )
    raw[start : start + len(packed)] = packed
    image.write_bytes(raw)
    dest = tmp_path / "out"
    report = carve(image, dest)
    assert report["false_endings_recovered"] == [start]
    recovered = report["outputs"][0]
    assert recovered["status"] == "complete"
    assert (dest / recovered["name"]).read_bytes() == photo
    verify_copy(raw, recovered, photo)
