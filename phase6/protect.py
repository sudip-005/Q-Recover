"""Optional pre-loss JPEG protection. Never sign unverified recovered bytes.

An APP15 record carries byte and position parity and an Ed25519 signature.
The trusted public key is supplied independently. Only the signature over
the original bytes can authorize a restore. No re-encoding or guessing.
"""

import argparse
import json
import os
import struct
from pathlib import Path

import numpy as np
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

from baseline.carve import MAX_BYTES, header_segments
from recover import validate_jpeg

from .catalog import bounded, sha

MAGIC = b"QRecover\x00\x01"
FIELDS = struct.Struct(">IIBI")
SIZE = 4 + len(MAGIC) + FIELDS.size + 64
PREFIX = b"\xff\xef" + (SIZE - 2).to_bytes(2, "big") + MAGIC
ODD = np.array([i.bit_count() % 2 == 1 for i in range(256)])


def parity(data):
    """One changed bit toggles its bit mask and its zero-based byte index."""
    values = np.frombuffer(data, dtype=np.uint8)
    mask = int(np.bitwise_xor.reduce(values, initial=0))
    position = 0
    for start in range(0, len(data), 65536):
        part = values[start : start + 65536]
        indices = np.arange(start, start + len(part), dtype=np.uint32)
        position ^= int(np.bitwise_xor.reduce(indices, where=ODD[part], initial=0))
    return mask, position


def slot(data):
    validate_jpeg(data)
    # Preserve first-position JFIF/Exif segments. Store immediately before SOS.
    return next(a - 4 for m, a, _ in header_segments(data) if m == 0xDA)


def protect(data, private):
    if not isinstance(private, Ed25519PrivateKey):
        raise TypeError("Expected signing key")
    if not 0 < len(data) <= MAX_BYTES - SIZE or PREFIX in data:
        raise ValueError("Duplicate record or unsupported size")
    pos = slot(data)
    header = PREFIX + FIELDS.pack(len(data), pos, *parity(data))
    record = header + private.sign(header + data)
    sealed = data[:pos] + record + data[pos:]
    if sealed.count(PREFIX) != 1:
        raise ValueError("Ambiguous protection record")
    validate_jpeg(sealed)
    return sealed


def restore(sealed, public):
    """Return original bytes and a provenance report, or fail closed."""
    if not isinstance(public, Ed25519PublicKey):
        raise TypeError("Expected a separately trusted Ed25519 public key")
    if not SIZE < len(sealed) <= MAX_BYTES or sealed.count(PREFIX) != 1:
        raise ValueError("Missing or ambiguous protection record")
    pos = sealed.index(PREFIX)
    if pos + SIZE > len(sealed):
        raise ValueError("Truncated record")
    header = sealed[pos : pos + SIZE - 64]
    signature = sealed[pos + SIZE - 64 : pos + SIZE]
    length, offset, mask, location = FIELDS.unpack(header[len(PREFIX) :])
    if length != len(sealed) - SIZE or offset != pos:
        raise ValueError("Length or position mismatch")
    body = sealed[:pos] + sealed[pos + SIZE :]
    correction = None
    try:
        public.verify(signature, header + body)
    except InvalidSignature:
        actual, index = parity(body)
        bit = mask ^ actual
        at = location ^ index
        if bit.bit_count() != 1 or at >= length:
            raise ValueError("No verified single-bit correction") from None
        buf = bytearray(body)
        buf[at] ^= bit
        body = bytes(buf)
        try:
            public.verify(signature, header + body)
        except InvalidSignature:
            raise ValueError("Signature mismatch after correction") from None
        correction = {
            "original_offset": at,
            "input_offset": at if at < pos else at + SIZE,
            "xor_mask": bit,
        }
    if PREFIX in body or slot(body) != pos or parity(body) != (mask, location):
        raise ValueError("Inconsistent protected JPEG")
    return body, {
        "schema": "q-recover-signed-v1",
        "status": "verified_repair" if correction else "verified_original",
        "input_sha256": sha(sealed),
        "original_sha256": sha(body),
        "key_sha256": sha(public.public_bytes_raw()),
        "record_offset": pos,
        "record_size": SIZE,
        "correction": correction,
    }


def write_new(path, data):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(data)


def run(mode, folder=None, key=None, source=None, out=None):
    if mode == "keygen":
        folder.mkdir(mode=0o700, parents=True, exist_ok=False)
        signing = Ed25519PrivateKey.generate()
        write_new(folder / "signing.key", signing.private_bytes_raw())
        write_new(folder / "trusted.pub", signing.public_key().public_bytes_raw())
        return {"public_key_sha256": sha(signing.public_key().public_bytes_raw())}
    material = bounded(key, 32)
    data = bounded(source, MAX_BYTES)
    if mode == "protect":
        result = protect(data, Ed25519PrivateKey.from_private_bytes(material))
        report = {
            "status": "protected",
            "original_sha256": sha(data),
            "protected_sha256": sha(result),
        }
    elif mode == "restore":
        result, report = restore(data, Ed25519PublicKey.from_public_bytes(material))
    else:
        raise ValueError("Invalid operation")
    if data != bounded(source, MAX_BYTES) or material != bounded(key, 32):
        raise ValueError("Input changed")
    write_new(out, result)
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    ops = p.add_subparsers(dest="mode", required=True)
    ops.add_parser("keygen").add_argument("folder", type=Path)
    for op in ("protect", "restore"):
        cli = ops.add_parser(op)
        for name in ("key", "source", "out"):
            cli.add_argument(name, type=Path)
    print(json.dumps(run(**vars(p.parse_args())), indent=2))
