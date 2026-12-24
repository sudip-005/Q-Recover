"""Phase 1 acceptance test. All formatting happens inside pytest's fresh tmp_path."""
import hashlib
import io
import json
import os
import platform
import random
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path

import pytest
from PIL import Image, features

from recover import extract, validate_jpeg

SEED = 42


def sample(progressive=False):
    pixels = random.Random(SEED).randbytes(128 * 96 * 3)
    buf = io.BytesIO()
    Image.frombytes("RGB", (128, 96), pixels).save(
        buf, "JPEG", quality=90, progressive=progressive
    )
    return buf.getvalue()


def test_roundtrip(tmp_path):
    image = tmp_path / "test.img"
    with image.open("xb") as handle:
        handle.truncate(32 * 1024**2)
    original = tmp_path / "original.jpg"
    original.write_bytes(sample())
    subprocess.run(["mkntfs", "-F", "-Q", "-c", "4096", str(image)], check=True)
    subprocess.run(["ntfscp", str(image), str(original), "/photo.jpg"], check=True)
    image.chmod(0o444)
    snapshot = image.read_bytes()
    output = tmp_path / "recovered.jpg"
    result = subprocess.run(
        [sys.executable, str(Path(__file__).with_name("recover.py")),
         str(image), "/photo.jpg", str(output)],
        check=True, capture_output=True, text=True,
    )
    report = json.loads(result.stdout)
    start = report["offset_bytes"]
    end = start + report["length_bytes"]
    assert output.read_bytes() == original.read_bytes() == snapshot[start:end]
    assert report["jpeg_sha256"] == hashlib.sha256(original.read_bytes()).hexdigest()
    assert report["dimensions"] == [128, 96]
    with pytest.raises(FileExistsError):
        extract(image, "/photo.jpg", image)
    with pytest.raises(FileExistsError):
        extract(image, "/photo.jpg", output)
    assert image.read_bytes() == snapshot
    assert report["source_sha256"] == hashlib.sha256(snapshot).hexdigest()
    report.update(seed=SEED, system=platform.system(), architecture=platform.machine(),
                  logical_cpus=os.cpu_count(), python=platform.python_version(),
                  packages={p: version(p) for p in ("dissect.ntfs", "dissect.util",
                            "dissect.cstruct", "Pillow", "pytest")},
                  codec=features.version("libjpeg_turbo"),
                  formatter=subprocess.getoutput("mkntfs --version").strip().splitlines()[0])
    print(json.dumps(report, indent=2))


@pytest.mark.parametrize("bad", [
    b"not jpeg", sample(True), sample()[:-2], sample() + b"extra",
    b"\xff\xd8\xff\xe0\xff\xff", b"\xff\xd8\xff\xc0\x00\x02\xff\xda\x00\x02\xff\xd9",
], ids=["non-jpeg", "progressive", "missing-eoi", "trailing", "bad-size", "undecodable"])
def test_reject(bad):
    with pytest.raises((ValueError, OSError)):
        validate_jpeg(bad)


def test_embedded_end_marker():
    data = sample()
    assert validate_jpeg(data[:2] + b"\xff\xfe\x00\x04\xff\xd9" + data[2:]) == (128, 96)
