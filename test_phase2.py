"""Small offline fixtures exercise the pilot without downloading the corpus."""

import itertools
import random

import pytest
from PIL import Image

from benchmark import pilot
from benchmark.blind import reader
from benchmark.layouts import CASES, layout, lost, verify_map
from benchmark.photos import digest, prepare
from benchmark.volume import BLOCK, SIZE

FREE = bytes(SIZE // BLOCK // 8)


@pytest.mark.parametrize(
    "case,k",
    [
        ("two", 2),
        ("four", 4),
        ("eight", 8),
        ("interleaved", 4),
        ("reordered", 4),
        ("missing", 4),
    ],
)
def test_fragment_shapes(case, k):
    lengths = [BLOCK * 13 + 12, BLOCK * 8]
    rows = layout(case, lengths, FREE, 123)
    assert rows == layout(case, lengths, FREE, 123)
    verify_map(rows, lengths, FREE)
    for row in rows:
        assert 1 + sum(b != a + 1 for a, b in itertools.pairwise(row)) == k
        assert (row != sorted(row)) == (case == "reordered")
        if case == "missing":
            gap = lost(case, row)
            assert gap and 0 not in gap and len(row) - 1 not in gap
    if case == "interleaved":
        assert max(row[0] for row in rows) < min(row[len(row) // 4] for row in rows)


@pytest.mark.parametrize("row", [[1, 1], [0, 3], [1, 4096], [2, 3], [1]])
def test_invalid_map(row):
    with pytest.raises(ValueError):
        verify_map([row], [2 * BLOCK], b"\x04" + FREE[1:])


def test_insufficient_clusters():
    with pytest.raises(ValueError):
        layout("eight", [7 * BLOCK], FREE, 1)


def test_bad_archive(tmp_path):
    archive = tmp_path / "bad.tgz"
    archive.write_bytes(b"incorrect archive")
    with pytest.raises(ValueError, match="pinned"):
        prepare(archive, tmp_path, 1)


def test_partition_leakage(monkeypatch):
    monkeypatch.setattr(pilot, "SPLITS", ["train", "test"])
    monkeypatch.setattr(pilot, "BATCH", 1)
    groups = [
        {
            "split": split,
            "photos": [{"author": "same", "sha256": i, "pixel_hash": i, "dhash": i}],
            "images": [
                {"case": c, "name": c + split, "image_sha256": c + split} for c in CASES
            ],
        }
        for i, split in enumerate(pilot.SPLITS)
    ]
    with pytest.raises(ValueError, match="author"):
        pilot.check_partitions(groups)
    groups[1]["photos"][0]["author"] = "different"
    with pytest.raises(ValueError, match="Near-duplicate"):
        pilot.check_partitions(groups)


def test_mini_pilot(tmp_path, monkeypatch):
    def fixtures(archive, keys, seed):
        result = []
        for i in range(2):
            photo = Image.frombytes(
                "RGB", (256, 256), random.Random(i).randbytes(256 * 256 * 3)
            )
            path = keys / "temp.jpg"
            photo.save(path, quality=90)
            sha = digest(path.read_bytes())
            result.append(
                {
                    "author": str(i),
                    "sha256": sha,
                    "length": path.stat().st_size,
                    "pixel_hash": sha,
                    "dhash": i * 255,
                }
            )
            path.rename(keys / (sha + ".jpg"))
        return result

    monkeypatch.setattr(pilot, "prepare", fixtures)
    monkeypatch.setattr(pilot, "SPLITS", ["train"])
    monkeypatch.setattr(pilot, "BATCH", 2)
    root = tmp_path / "run"
    pilot.build(root, None)
    with pytest.raises(FileExistsError):
        pilot.build(root, None)
    result = pilot.replay(root)
    assert result["images"] == 7
    assert result["denied_opens"] == 28
    assert result["byte_exact_replays"] == 6
    assert result["ntfs_replays"] == 1
    assert result["complete_targets"] == 12
    assert result["incomplete_targets"] == 2
    image = next((root / "inputs" / "train").glob("*.img"))
    with pytest.raises(ValueError, match="runtime"):
        reader(image, [pilot.Path("/usr/bin/env")])
    with image.open("r+b") as f:
        f.write(b"bad")
    with pytest.raises(ValueError, match="Source image changed"):
        pilot.replay(root)
