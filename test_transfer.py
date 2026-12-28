import io
import shutil
import struct

import numpy as np
import pytest
from PIL import Image

from benchmark.volume import BLOCK
from phase6.catalog import STEP, sha
from phase6.consensus import acquire, choose, combine
from phase6.deep import find, inside, thumbnail, viable
from phase6.demo import build, sample
from phase6.reader import recover
from phase6.residue import inspect
from phase6.shift import step_score


def exif(n, offset=44):
    payload = b"Exif\0\0II*\0" + struct.pack("<IHIH", 8, 0, 14, 2)
    return (
        payload + struct.pack("<HHIIHHII", 513, 4, 1, offset, 514, 4, 1, n) + bytes(4)
    )


def test_declared_thumbnail_and_bounds():
    stream = io.BytesIO()
    Image.new("RGB", (96, 64), "navy").save(stream, "JPEG")
    photo = stream.getvalue()
    tag = exif(len(photo))
    assert thumbnail(tag) == (len(tag), len(photo))
    assert thumbnail(tag[:25]) is None
    assert thumbnail(b"Exif\0\0MM\0*" + bytes([255]) * 40) is None
    prefix = b"\xff\xd8\xff\xe1" + (len(tag) + len(photo) + 2).to_bytes(2, "big") + tag
    assert viable(prefix + photo) and viable(prefix + photo[:2])
    assert not viable(prefix + b"\xff\xd9")
    assert not viable(prefix + photo[:-2] + b"xx")
    spans = [(BLOCK, len(prefix) + len(photo))]
    assert inside(
        prefix + photo, spans, {"header": BLOCK + len(prefix), "bytes": len(photo)}
    )
    assert not inside(
        prefix + photo, spans, {"header": BLOCK + len(prefix), "bytes": len(photo) - 1}
    )
    assert not viable(b"\xff\xd8\xff\xef\0\x01")


def test_unique_retry_abstains_on_tie_or_budget():
    photo = sample(7)
    tail = photo[BLOCK:]
    raw = photo + bytes(-len(photo) % BLOCK)
    spans = [(0, BLOCK), (BLOCK, len(raw) - BLOCK)]
    result, stats = find(raw, 0, spans, {0}, {})
    assert result[1] == photo and not stats["cut"]
    assert find(raw, 0, spans, {0, BLOCK}, {})[0] is None
    duplicate = spans + [(len(raw), len(tail))]
    result, stats = find(raw + tail, 0, duplicate, {0}, {})
    assert result is None and stats["paths"] == 2
    result, stats = find(raw + tail, 0, duplicate, {0}, {}, cap=2)
    assert result is None and stats["cut"] and stats["paths"] == 1


@pytest.mark.parametrize("i", [0, 255, 256, 511])
def test_free_fragment_disagreement(tmp_path, i):
    photo = sample(1)
    (tmp_path / "file").write_bytes(photo)
    src = 2 * BLOCK
    clone = bytearray(photo[src : src + BLOCK])
    clone[i] ^= 1
    pos = (len(photo) + BLOCK - 1) // BLOCK * BLOCK
    raw = photo + bytes(pos - len(photo)) + clone
    row = {"status": "review", "name": "file", "extents": [[0, len(photo)]]}
    bits = (1 << (pos // BLOCK)).to_bytes(8, "little")
    inspect([row], tmp_path, raw, bits)
    assert "residue_conflict" not in row
    inspect([row], tmp_path, raw, bytes(8))
    assert row["residue_conflict"]["file_offset"] == src + i
    assert row["residue_conflict"]["other_offset"] == pos + i


def test_vote_uses_only_observed_bytes_and_sectors():
    a = bytes(STEP)
    b = b"b" + a[1:]
    c = a[:-1] + b"c"
    assert choose([b, a, c]) == a
    assert choose([a, b, b]) == b
    with pytest.raises(ValueError, match="majority"):
        choose([a, b, b"x" + a[1:]])
    with pytest.raises(ValueError, match="majority"):
        choose([b, c, b"\0d" + a[2:]])
    with pytest.raises(ValueError):
        choose([b, c, a[:-1]])
    # A shared error survives even with unanimous support.
    wrong = bytes(BLOCK) + b + bytes(BLOCK - STEP)
    assert combine([wrong] * 3, b"\0") == (wrong, [])
    with pytest.raises(ValueError, match="outside"):
        combine([bytes(len(wrong)), wrong, wrong], b"\x02")
    with pytest.raises(ValueError, match="stationary"):
        combine(
            [bytes(BLOCK) + bytes([1]) * BLOCK, bytes(2 * BLOCK), bytes(2 * BLOCK)],
            b"\0",
        )


def test_shift_at_split_mcu_row():
    plane = np.zeros((128, 160))
    assert step_score(plane, 16, 16)[0] == 0
    plane[48:, 64:] = 32
    plane[64:, :64] = 32
    assert step_score(plane, 16, 16)[1:] == (64, 48)
    assert step_score(plane[:32], 16, 16) is None


@pytest.mark.skipif(not shutil.which("mkntfs"), reason="needs NTFS utilities")
def test_index_free_repeat_reader(tmp_path):
    image, inventory, pos, originals = build(tmp_path / "fixture")
    paths = [tmp_path / f"read{i}" for i in range(3)]
    raw = image.read_bytes()
    for i, path in enumerate(paths):
        damaged = bytearray(raw)
        damaged[pos[1] + i * STEP + 4] ^= 1
        path.write_bytes(damaged)
    with pytest.raises(ValueError, match="separate"):
        acquire([image, image, image])
    with pytest.raises(ValueError, match="separately"):
        recover(paths[0], tmp_path / "fail", inventory, read_set=paths[1:])
    dest = tmp_path / "out"
    report = recover(paths[0], dest, read_set=paths[1:])
    assert report["source_sha256"] == sha(raw)
    assert len(report["consensus"]["sectors"]) == 3
    assert report["counts"]["complete"] == 0
    row = next(r for r in report["outputs"] if r["header"] == pos[0])
    assert row["warning"] and row["status"] == "review"
    assert (dest / row["name"]).read_bytes() == originals[0]
    paths[1].write_bytes(paths[0].read_bytes())
    with pytest.raises(ValueError, match="duplicated"):
        acquire(paths)


def test_recount_rejects_hidden_failure():
    from phase7.report72 import checked

    row = {"header": 0, "status": "review"}
    item = dict(row, exact=False, target=True, warning=False, damaged=True)
    report = {
        "warnings": 0,
        "outputs": [row],
        "counts": {"complete": 0},
        "inventory_sha256": None,
        "comparison_sha256": None,
        "threshold": None,
        "consensus": None,
        "deep": True,
    }
    result = {
        "report": report,
        "arm": "single-deep",
        "outcomes": [item],
        "counts": {
            "targets": 8,
            "damaged": 8,
            "full": 1,
            "withheld": 1,
            "wrong": 1,
            "wrong_damaged": 1,
        },
    }
    counts, successful = checked(result)
    assert not successful and counts["quiet_wrong"] == 1
    result["counts"]["wrong"] = 0
    with pytest.raises(ValueError, match="Counts"):
        checked(result)
    item["exact"] = True
    with pytest.raises(ValueError, match="Invalid exact"):
        checked(result)


def test_bootstrap_resamples_complete_groups():
    from phase7.report72 import interval

    assert interval({"single": [2], "second": [-1, -1]}) == [0, 0]
    assert interval({"single": [2], "second": [0]}) == [0.125, 0.125]


def test_spare_cluster_content_scored_separately():
    from phase7.report72 import content_counts

    originals = {str(i): sha(bytes([i])) for i in range(8)}
    rows = [
        {"header": 1, "status": "review", "sha256": originals["1"], "warning": True},
        {"header": 2, "status": "review", "sha256": originals["1"]},
        {"header": 3, "status": "partial"},
    ]
    result = content_counts({"outputs": rows}, originals)
    assert result["content_exact"] == result["alert_content_exact"] == 1
    assert result["quiet_content_wrong"] == 1
    with pytest.raises(ValueError):
        content_counts({"outputs": rows}, {})
