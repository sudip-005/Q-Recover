"""Restore contiguous protected JPEGs from free space on one NTFS image."""

import argparse
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from dissect.ntfs import NTFS

from benchmark.volume import BLOCK, allocated
from recover import read_image, volume_bitmap

from .catalog import bounded, sha
from .protect import FIELDS, MAX_BYTES, PREFIX, SIZE, restore


def extents(raw, bits):
    """Use the position inside each record even when the JPEG SOI is damaged."""
    pos = -1
    probes = 0
    inspected = 0
    while True:
        pos = raw.find(PREFIX, pos + 1)
        if pos < 0 or pos + SIZE > len(raw):
            return
        if allocated(bits, pos // BLOCK):
            continue
        probes += 1
        if probes > 8192:
            raise ValueError("Too many candidate records")
        size, offset, _, _ = FIELDS.unpack_from(raw, pos + len(PREFIX))
        start = pos - offset
        end = start + size + SIZE
        if (
            start < 0
            or start % BLOCK
            or offset < 2
            or offset >= size
            or size + SIZE > MAX_BYTES
            or end > len(raw)
        ):
            continue
        if any(
            allocated(bits, b) for b in range(start // BLOCK, (end - 1) // BLOCK + 1)
        ):
            continue
        inspected += end - start
        if inspected > 512 * 1024**2:
            raise ValueError("Inspection budget exceeded")
        yield start, end


def recover(image, key, out):
    material = bounded(key, 32)
    public = Ed25519PublicKey.from_public_bytes(material)
    raw = read_image(image)
    fs = NTFS(io.BytesIO(raw))
    if fs.cluster_size != BLOCK:
        raise ValueError("Expected 4 KiB clusters")
    bits = volume_bitmap(fs, len(raw))
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists() or out.is_symlink():
        raise FileExistsError(out)
    rows = []
    refused = 0
    used = set()
    with TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp) / "files"
        stage.mkdir(mode=0o700)
        for start, end in extents(raw, bits):
            try:
                data, proof = restore(raw[start:end], public)
            except (ValueError, OSError, SyntaxError):
                refused += 1
                continue
            blocks = set(range(start // BLOCK, (end - 1) // BLOCK + 1))
            if blocks & used:
                raise ValueError("Overlapping authenticated ranges")
            used.update(blocks)
            name = f"{start:012x}.jpg"
            with (stage / name).open("xb") as f:
                f.write(data)
            rows.append(dict(proof, name=name, header=start, input_length=end - start))
        report = {
            "schema": "q-recover-signed-volume-v1",
            "source_sha256": sha(raw),
            "key_sha256": sha(material),
            "failed_verifications": refused,
            "outputs": rows,
        }
        (stage / "report.json").write_text(json.dumps(report, indent=2) + "\n")
        if read_image(image) != raw or bounded(key, 32) != material:
            raise ValueError("Input changed before export")
        if out.exists() or out.is_symlink():
            raise FileExistsError(out)
        stage.rename(out)
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("image", "key", "out"):
        p.add_argument(arg, type=Path)
    r = recover(**vars(p.parse_args()))
    print(len(r["outputs"]), "verified files")
