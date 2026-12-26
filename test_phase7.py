import shutil

import pytest

from benchmark.volume import BLOCK, SIZE, allocated, bitmap, format_volume
from phase6.corroboration import changed_sectors, conflicting_copies, read_again
from phase6.demo import build, sample
from phase6.reader import recover


@pytest.mark.parametrize("start,count", [(0, 1), (511, 16), (1023, 2), (1535, 1)])
def test_burst_on_boundary(start, count):
    a = bytes(1536)
    b = a[:start] + b"z" * count + a[start + count :]
    c = a[:17] + b"x" + a[18:-1] + b"y"
    result = conflicting_copies({4: a, 5: b, 6: c, 7: a[:-1], 8: a})
    assert set(result) == {4, 5, 8}
    assert result[4] == [{"other_header": 5, "file_offset": start, "span": count}]
    assert len(result[5]) == 2
    assert not conflicting_copies({0: a, 1: b"x" * 17 + a[17:]})


def test_offset_mapping_and_slack():
    assert changed_sectors(bytes(4096), b"x" * 4096, [[2048, 512], [0, 31]]) == [
        {"file_offset": 0, "source_offset": 2048, "bytes": 512},
        {"file_offset": 512, "source_offset": 0, "bytes": 31},
    ]
    assert not changed_sectors(bytes(512), bytes(511) + b"x", [[0, 511]])


@pytest.mark.skipif(not shutil.which("mkntfs"), reason="needs NTFS utilities")
def test_separate_reads(tmp_path):
    image, inventory, pos, originals = build(tmp_path / "demo")
    copy = tmp_path / "copy"
    raw = image.read_bytes()
    bits = bitmap(image)
    copy.write_bytes(raw)
    with pytest.raises(ValueError, match="separate"):
        read_again(image, image, raw, bits)
    with pytest.raises(ValueError, match="Allocation"):
        read_again(image, copy, raw, b"")
    with pytest.raises(ValueError, match="separately"):
        recover(image, tmp_path / "unused", inventory, compare_image=copy)
    assert read_again(image, copy, raw, bits) == raw
    other = bytearray(raw)
    for offset in (pos[1] + 7, pos[4] + 1):
        other[offset] ^= 1
    copy.write_bytes(other)
    dest = tmp_path / "out"
    report = recover(image, dest, compare_image=copy)
    assert not report["counts"]["complete"]
    rows = {r["header"]: r for r in report["outputs"] if "read_conflicts" in r}
    assert set(rows) == {pos[0], pos[4]}
    assert rows[pos[4]]["status"] == "partial"
    assert rows[pos[0]]["read_conflicts"][0]["file_offset"] == 3 * BLOCK
    assert (dest / rows[pos[0]]["name"]).read_bytes() == originals[0]
    assert image.read_bytes() == raw
    other[77] ^= 1
    copy.write_bytes(other)
    with pytest.raises(ValueError, match="boot"):
        read_again(image, copy, raw, bits)


@pytest.mark.skipif(not shutil.which("mkntfs"), reason="needs NTFS utilities")
def test_two_copies_neither_promoted(tmp_path):
    image = tmp_path / "disk"
    format_volume(image)
    bits = bitmap(image)
    a = sample(1)
    b = bytearray(a)
    b[BLOCK + 2302] ^= 1
    n = (len(a) + BLOCK - 1) // BLOCK
    start = next(
        i
        for i in range(SIZE // BLOCK - 2 * n - 4)
        if all(not allocated(bits, j) for j in range(i, i + 2 * n + 4))
    )
    with image.open("r+b") as f:
        for i, data in enumerate((a, b)):
            f.seek((start + 1 + i * (n + 2)) * BLOCK)
            f.write(data)
    rows = recover(image, tmp_path / "out")["outputs"]
    assert len(rows) == 2
    for row in rows:
        assert row["reason"] == "copy_conflict" and row["status"] == "review"
        assert row["copy_conflicts"][0]["file_offset"] == BLOCK + 2302


def test_raw_gap(tmp_path):
    import json

    from phase7.raw import run

    data = sample(1)
    path = tmp_path / "image"
    chunks = bytes(512) + data[:8192] + bytes(2048) + data[8192:]
    path.write_bytes(chunks + bytes(-len(chunks) % 512))
    folder = tmp_path / "out"
    run(path, folder)
    (record,) = json.loads((folder / "report.json").read_text())["outputs"]
    assert (folder / record["name"]).read_bytes() == data
