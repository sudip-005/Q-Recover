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


@pytest.mark.skipif(not shutil.which("mkntfs"), reason="needs NTFS utilities")
def test_verified_complementary_reads(tmp_path):
    from phase6.catalog import make_index
    from phase7.reconcile import reconcile, replay

    image, _, pos, originals = build(tmp_path / "demo")
    path = tmp_path / "ref.jpg"
    path.write_bytes(originals[0])
    index = tmp_path / "blocks.json"
    index.write_bytes(make_index([path]))
    # These are different damaged, decodable observations. Neither is the original.
    raw = bytearray(image.read_bytes())
    raw[pos[0] + 100] ^= 1
    image.write_bytes(raw)
    other = tmp_path / "other"
    second = bytearray(raw)
    second[pos[0] + 100] ^= 1
    second[pos[0] + 1400] ^= 2
    other.write_bytes(second)
    out = tmp_path / "result"
    report = reconcile(image, other, index, out)
    (verified,) = [r for r in report["outputs"] if r["status"] == "complete"]
    assert verified["reason"] == "complementary_reads"
    assert {r["acquisition"] for r in verified["sources"]} == {0, 1}
    assert (
        replay([raw, second], verified["sources"])
        == originals[0]
        == (out / verified["name"]).read_bytes()
    )
    assert len(list(out.glob("*.jpg"))) == 1
    assert not any(
        r["status"] == "complete" and r["blind_status"] != "review"
        for r in report["outputs"]
    )
    with pytest.raises(FileExistsError):
        reconcile(image, other, index, out)
    other.write_bytes(raw)
    repeated = reconcile(image, other, index, tmp_path / "persistent")
    assert all(r["status"] == "withheld" for r in repeated["outputs"])


def test_ambiguous_two_read_match(tmp_path):
    from phase6.catalog import Catalog, make_index
    from phase7.reconcile import choose, replay

    a = sample(7)
    b = bytearray(a)
    b[100] ^= 1
    c = bytearray(a)
    c[200] ^= 1
    files = [tmp_path / "a", tmp_path / "b"]
    for p, data in zip(files, [a, b], strict=True):
        p.write_bytes(data)
    catalog = Catalog(make_index(files))
    assert choose(c, a, catalog) is None
    assert choose(a, c, catalog) == (a, [])
    with pytest.raises(ValueError):
        replay(
            [a, b],
            [{"acquisition": 1, "source_offset": 0, "file_offset": 1, "bytes": 2}],
        )


def test_paired_bootstrap_and_zero_denominators():
    from phase7.report import interval

    assert interval({"a-1": (1, 10), "b-2": (2, 20)}) == {
        "points": 10,
        "low": 10,
        "high": 10,
    }
    with pytest.raises(ValueError):
        interval({"a-1": (1, 0)})


def test_audit_rejects_duplicate_or_changed_volume():
    from phase7.audit import audit

    seal = {"images": {"trial.img": "ok"}}
    row = {"tool": "review", "volume": "trial", "hash": "ok"}
    with pytest.raises(ValueError, match="repeated"):
        audit([row, row], seal)
    with pytest.raises(ValueError, match="Changed"):
        audit([{**row, "hash": "altered"}], seal)
    with pytest.raises(ValueError, match="bundle"):
        audit([row], seal)


def test_provenance_short_tail_and_reordered_clusters():
    from phase7.reconcile import provenance, replay

    a = b"x" * 4096 + b"a" * 4096
    b = b"b" * 4096 + b"y" * 4096
    sections = provenance([[4096, 4096], [0, 53]], 4149, [[3584, 565]])
    assert replay([a, b], sections) == b"a" * 3584 + b"y" * 512 + b"b" * 53
    assert [r["file_offset"] for r in sections] == [0, 3584, 4096]


def test_changed_labels_and_unsupported_claim(tmp_path):
    from phase7.score import check_damage, verify_files

    data = b"file"
    truth = {0: (data, {"clusters": [0], "damaged": [0]})}
    with pytest.raises(ValueError, match="bit count"):
        check_damage(b"xxxx", bytes(1), truth, "single")
    with pytest.raises(ValueError, match="Mismatch"):
        check_damage(data, bytes(1), truth, "single")
    (tmp_path / "candidate").write_bytes(data)
    record = {
        "header": 0,
        "status": "complete",
        "name": "candidate",
        "extents": [[0, 4]],
    }
    with pytest.raises(ValueError, match="Blind acceptance"):
        verify_files(tmp_path, data, bytes(1), [record], truth, "review")
    with pytest.raises(ValueError, match="allocation"):
        verify_files(tmp_path, data, b"\1", [record], truth, "review")


def test_bundle_integrity(tmp_path):
    from benchmark.pilot import save
    from phase7.check import check, inventory

    p = tmp_path / "observation"
    p.write_bytes(b"original")
    save(tmp_path / "inventory.json", inventory(tmp_path))
    p.write_bytes(b"changed")
    with pytest.raises(ValueError, match="evidence"):
        check(tmp_path, tmp_path / "out")


def test_unlisted_preview_requires_independent_verification(tmp_path):
    from benchmark.score import photorec
    from phase7.score import embedded_previews

    (tmp_path / "report.xml").write_text("<dfxml/>")
    name = "t0000008.jpg"
    (tmp_path / name).write_bytes(b"preview")
    with pytest.raises(ValueError, match="Unreported"):
        list(photorec(tmp_path))
    extra = []
    assert not list(photorec(tmp_path, sidecars=extra))
    assert extra == [name]
    raw = b"preview---preview"
    (row,) = embedded_previews(tmp_path, raw, {4096: (b"parent-preview", {})}, extra)
    assert row["possible_offsets"] == [0, 10]
    with pytest.raises(ValueError, match="Unverified"):
        embedded_previews(tmp_path, raw, {}, extra)
    with pytest.raises(ValueError, match="Unknown"):
        embedded_previews(tmp_path, raw, {}, ["arbitrary.jpg"])


def test_salvage_allows_disjoint_sectors_only(tmp_path):
    from phase7.score import verify_files

    data = b"a" * 4096
    files = []
    for off in (0, 1024):
        (tmp_path / str(off)).write_bytes(data[:512])
        files.append({"name": str(off), "file_offset": off, "extents": [[off, 512]]})
    r = {"header": 0, "status": "partial", "parts": files, "extents": []}
    args = (tmp_path, data, bytes(1), [r], {0: (data, {"damaged": [0]})}, "index")
    assert verify_files(*args)[0]["salvaged_bytes"] == 1024
    files[1]["extents"] = [[256, 512]]
    with pytest.raises(ValueError, match="physical"):
        verify_files(*args)
    files[1]["extents"] = [[1024, 512]]
    files[1]["file_offset"] = 256
    with pytest.raises(ValueError, match="logical"):
        verify_files(*args)
