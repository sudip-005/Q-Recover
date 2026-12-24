"""Extract a known, intact JPEG from a controlled NTFS volume image."""
import argparse
import hashlib
import io
import json
from pathlib import Path
from stat import S_ISREG

from dissect.ntfs import NTFS
from PIL import Image


def validate_jpeg(data):
    """Limit the pilot to baseline SOF0 and a single entropy-coded scan."""
    if not data.startswith(b"\xff\xd8"):
        raise ValueError("Expected JPEG SOI")
    pos = 2
    baseline = False
    while pos < len(data):
        if data[pos] != 255:
            raise ValueError("Expected JPEG marker")
        while pos < len(data) and data[pos] == 255:
            pos += 1
        if pos + 3 > len(data):
            raise ValueError("Truncated JPEG header")
        marker = data[pos]
        pos += 1
        size = int.from_bytes(data[pos:pos+2], "big")
        if size < 2 or pos + size > len(data):
            raise ValueError("Invalid segment length")
        if marker == 0xC0 and not baseline:
            baseline = True
        elif marker == 0xDA and baseline:
            pos += size
            break
        elif marker not in (0xC4, 0xDB, 0xDD, 0xFE) and not 0xE0 <= marker <= 0xEF:
            raise ValueError("Unsupported JPEG marker or frame")
        pos += size
    else:
        raise ValueError("Missing scan")

    # Skip stuffed bytes and restart markers. Ignore marker-like bytes in APP data.
    while True:
        pos = data.find(b"\xff", pos)
        if pos < 0:
            raise ValueError("Missing JPEG EOI")
        while pos < len(data) and data[pos] == 255:
            pos += 1
        marker = data[pos:pos+1]
        pos += 1
        if marker == b"\xd9" and pos == len(data):
            break
        if marker != b"\x00" and not b"\xd0" <= marker <= b"\xd7":
            raise ValueError("Unexpected scan marker or trailing data")

    with Image.open(io.BytesIO(data), formats=["JPEG"]) as photo:
        photo.load()
        return photo.size


def extract(source: Path, name: str, destination: Path):
    if not S_ISREG(source.stat().st_mode):
        raise ValueError("Use a regular volume image")
    with source.open("rb") as disk:
        before = hashlib.file_digest(disk, "sha256").hexdigest()
        disk.seek(0)
        volume = NTFS(disk)
        record = volume.mft.get(name)
        size = record.size()
        if not record.is_file() or not 0 < size <= 64 * 1024**2:
            raise ValueError("Expected a file up to 64 MiB")
        runs = record.dataruns()
        if len(runs) != 1 or runs[0][0] is None or size > runs[0][1] * volume.cluster_size:
            raise ValueError("Expected one non-resident, non-sparse run")
        offset = runs[0][0] * volume.cluster_size
        data = record.open().read(size)
        disk.seek(offset)
        if len(data) != size or data != disk.read(size):
            raise ValueError("Stream does not match the raw source bytes")
        dimensions = validate_jpeg(data)
        disk.seek(0)
        if hashlib.file_digest(disk, "sha256").hexdigest() != before:
            raise RuntimeError("Source changed during extraction")

    # Exclusive creation also prevents overwriting an alias of the image.
    with destination.open("xb") as output:
        output.write(data)
    return dict(source_sha256=before, offset_bytes=offset, length_bytes=size,
                dimensions=list(dimensions), jpeg_sha256=hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("ntfs_path")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(json.dumps(extract(args.image, args.ntfs_path, args.output), indent=2))
