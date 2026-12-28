"""Extract a known, intact JPEG from a controlled NTFS volume image."""

import argparse
import hashlib
import io
import json
from pathlib import Path
from stat import S_ISREG

from dissect.ntfs import NTFS, c_ntfs
from PIL import Image


def validate_jpeg(data):
    """Limit the pilot to baseline SOF0 and a single entropy-coded scan."""
    if not data.startswith(b"\xff\xd8"):
        raise ValueError("Expected JPEG SOI")
    pos = 2
    components = None
    while pos < len(data):
        if data[pos] != 255:
            raise ValueError("Expected JPEG marker")
        while pos < len(data) and data[pos] == 255:
            pos += 1
        if pos + 3 > len(data):
            raise ValueError("Truncated JPEG header")
        marker = data[pos]
        pos += 1
        size = int.from_bytes(data[pos : pos + 2], "big")
        if size < 2 or pos + size > len(data):
            raise ValueError("Invalid segment length")
        if marker == 0xC0 and components is None:
            if size < 11 or data[pos + 2] != 8 or size != 8 + 3 * data[pos + 7]:
                raise ValueError("Invalid baseline frame")
            components = data[pos + 8 : pos + size : 3]
            if len(set(components)) != len(components):
                raise ValueError("Duplicate frame component")
        elif marker == 0xDA and components is not None:
            if (
                size != 6 + 2 * len(components)
                or data[pos + 2] != len(components)
                or set(data[pos + 3 : pos + size - 3 : 2]) != set(components)
                or data[pos + size - 3 : pos + size] != b"\x00\x3f\x00"
            ):
                raise ValueError("Expected one complete sequential scan")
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
        marker = data[pos : pos + 1]
        pos += 1
        if marker == b"\xd9" and pos == len(data):
            break
        if marker != b"\x00" and not b"\xd0" <= marker <= b"\xd7":
            raise ValueError("Unexpected scan marker or trailing data")

    with Image.open(io.BytesIO(data), formats=["JPEG"]) as photo:
        photo.load()
        return photo.size


def volume_bitmap(volume, length):
    """Require a complete NTFS data area. Exclude any partial backup cluster."""
    sector, block = volume.sector_size, volume.cluster_size
    advertised = volume.boot_sector.NumberSectors * sector
    if (
        sector <= 0
        or block < sector
        or block % sector
        or advertised <= 0
        or length not in (advertised, advertised + sector)
    ):
        raise ValueError("Inconsistent NTFS volume length")
    clusters = advertised // block
    bitmap = volume.mft.get("$Bitmap")
    required = (clusters + 7) // 8
    if not clusters or bitmap.size() < required:
        raise ValueError("Short NTFS allocation bitmap")
    bits = bytearray(bitmap.open().read(required))
    if len(bits) != required:
        raise ValueError("Short NTFS allocation bitmap")
    if clusters % 8:
        bits[-1] |= (255 << (clusters % 8)) & 255
    if length // block > len(bits) * 8:
        bits.append(255)
    return bytes(bits)


def read_image(path):
    """Read one bounded snapshot, even when the underlying length changes."""
    if not path.is_file() or not 0 < (length := path.stat().st_size) <= 256 * 1024**2:
        raise ValueError("Expected a regular small NTFS image")
    with path.open("rb") as stream:
        data = stream.read(length + 1)
    if len(data) != length:
        raise ValueError("Image changed during read")
    return data


def extract(source: Path, name: str, destination: Path):
    if not S_ISREG(source.stat().st_mode):
        raise ValueError("Use a regular volume image")
    with source.open("rb") as disk:
        before = hashlib.file_digest(disk, "sha256").hexdigest()
        disk.seek(0)
        volume = NTFS(disk)
        record = volume.mft.get(name)
        flags = (
            c_ntfs.ATTRIBUTE_FLAG_COMPRESSION_MASK
            | c_ntfs.ATTRIBUTE_FLAG_ENCRYPTED
            | c_ntfs.ATTRIBUTE_FLAG_SPARSE
        )
        if (
            not record.header.Flags & c_ntfs.FILE_RECORD_SEGMENT_IN_USE
            or record.resident
            or record.is_reparse_point()
            or any(attr.header.flags & flags for attr in record.attributes.DATA)
        ):
            raise ValueError("Expected an active plain non-resident file")
        size = record.size()
        if not record.is_file() or not 0 < size <= 64 * 1024**2:
            raise ValueError("Expected a file up to 64 MiB")
        runs = record.dataruns()
        if (
            len(runs) != 1
            or runs[0][0] is None
            or size > runs[0][1] * volume.cluster_size
        ):
            raise ValueError("Expected one non-resident, non-sparse run")
        bits = volume_bitmap(volume, source.stat().st_size)
        start, count = runs[0]
        if (
            start < 0
            or count <= 0
            or start + count > len(bits) * 8
            or (start + count) * volume.cluster_size > source.stat().st_size
            or any(
                not bits[i // 8] & (1 << (i % 8)) for i in range(start, start + count)
            )
        ):
            raise ValueError("File occupies unallocated or invalid clusters")
        offset = start * volume.cluster_size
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
    return {
        "source_sha256": before,
        "offset_bytes": offset,
        "length_bytes": size,
        "dimensions": list(dimensions),
        "jpeg_sha256": hashlib.sha256(data).hexdigest(),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("ntfs_path")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(json.dumps(extract(args.image, args.ntfs_path, args.output), indent=2))
