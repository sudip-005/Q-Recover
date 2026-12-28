"""Audit the raw protected trials against original data, independently of restore()."""

import argparse
import json
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from benchmark.photos import digest
from benchmark.pilot import save
from benchmark.volume import BLOCK, allocated, bitmap
from phase6.protect import PREFIX, SIZE

from .calibrate73 import TEST
from .fixtures import verified


def audit(trial, runs, out):
    keys = trial / "private"
    groups = json.loads(verified(keys / "test.json", TEST))
    results = []
    for src, photos in groups.items():
        for i in range(0, len(photos), 10):
            tag = f"signed-{src}-{i // 10:02d}"
            root = runs / tag
            files = root / "result/files"
            report = json.loads((files / "report.json").read_bytes())
            image = root / "protected.img"
            raw = verified(image, report["source_sha256"])
            bits = bitmap(image)
            key = Ed25519PublicKey.from_public_bytes(
                verified(root / "trusted.pub", report["key_sha256"])
            )
            used = set()
            for row, p in zip(report["outputs"], photos[i : i + 10], strict=True):
                h, n = row["header"], row["input_length"]
                if (
                    h < 0
                    or h % BLOCK
                    or n != p["length"] + SIZE
                    or h + n > len(raw)
                    or row["name"] != f"{h:012x}.jpg"
                ):
                    raise ValueError("Unexpected range or name")
                blocks = set(range(h // BLOCK, (h + n - 1) // BLOCK + 1))
                if used & blocks or any(allocated(bits, c) for c in blocks):
                    raise ValueError("Invalid protected allocation")
                used.update(blocks)
                stored = raw[h : h + n]
                original = verified(keys / (p["sha256"] + ".jpg"), p["sha256"])
                got = verified(files / row["name"], row["original_sha256"])
                if got != original or digest(stored) != row["input_sha256"]:
                    raise ValueError("Content mismatch")
                pos = stored.index(PREFIX)
                tag_end = pos + SIZE
                proof = row["correction"]
                restored = bytearray(stored)
                mask = proof["xor_mask"]
                if mask.bit_count() != 1 or not tag_end <= proof["input_offset"] < n:
                    raise ValueError("Expected one post-record bit")
                restored[proof["input_offset"]] ^= mask
                if restored[:pos] + restored[tag_end:] != got:
                    raise ValueError("Correction does not reproduce original")
                key.verify(
                    stored[tag_end - 64 : tag_end], stored[pos : tag_end - 64] + got
                )
            results.append(
                {
                    "group": tag,
                    "source": digest(raw),
                    "rechecked": len(report["outputs"]),
                }
            )
    save(out, results)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("trial", "runs", "out"):
        p.add_argument(arg, type=Path)
    audit(**vars(p.parse_args()))
