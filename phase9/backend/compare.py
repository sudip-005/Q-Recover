"""Blind readers share one image. Only the evaluator has the simulated original."""

import base64
import os
import shutil
import subprocess
import time
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from baseline.carve import carve
from benchmark.compare import OPTIONS
from benchmark.score import photorec, verify_copy
from phase6.protect import SIZE, protect, restore, slot
from phase6.reader import sha


def encode_bytes(value):
    return base64.b64encode(value).decode("ascii")


def preloss(data):
    """Retain the signed APP15 record separately. The throwaway secret never leaves this function."""
    signing = Ed25519PrivateKey.generate()
    offset = slot(data)
    record = protect(data, signing)[offset : offset + SIZE]
    return offset, record, signing.public_key()


def signed_check(reference, data):
    offset, record, key = reference
    proof = {
        "public": encode_bytes(key.public_bytes_raw()),
        "record": encode_bytes(record),
        "status": "unverified",
    }
    if not data or len(data) < offset:
        return proof
    try:
        body, result = restore(data[:offset] + record + data[offset:], key)
    except ValueError:
        return proof
    return {
        **proof,
        "status": result["status"],
        "correction": result["correction"],
        "restored": sha(body),
    }


def elapsed(start):
    return round((time.perf_counter() - start) * 1000, 3)


def assess(folder, records, raw, header, original, ms):
    selected = [r for r in records if r["header"] == header and r.get("name")]
    if not selected:
        return {"ms": ms, "status": "none", "size": 0}
    if len(selected) != 1:
        raise ValueError("Ambiguous output at the target header")
    r = selected[0]
    data = (folder / r["name"]).read_bytes()
    verify_copy(raw, r, data)
    state = (
        "partial"
        if r["status"] == "partial"
        else "exact"
        if data == original
        else "different"
    )
    return {
        "ms": ms,
        "status": state,
        "size": len(data),
        "hash": sha(data),
        "extents": r["extents"],
    }


def photo(image, raw, header, original):
    exe = shutil.which("photorec_win.exe" if os.name == "nt" else "photorec")
    if not exe:
        return {"status": "unavailable"}
    dest = image.parent / "photo"
    dest.mkdir()
    started = time.perf_counter()
    try:
        subprocess.run(
            [
                str(Path(exe).resolve()),
                "/d",
                "pr",
                "/cmd",
                str(image.resolve()),
                OPTIONS,
            ],
            env={**os.environ, "TERM": "xterm", "HOME": str(dest)},
            cwd=dest,
            check=True,
            timeout=12,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except (subprocess.SubprocessError, OSError):
        return {"status": "unavailable"}
    ms = elapsed(started)
    folder = dest / "pr.1"
    if not (folder / "report.xml").is_file():
        return {"status": "unavailable"}
    return assess(
        folder, list(photorec(folder, sidecars=[])), raw, header, original, ms
    )


def comparison(image, raw, header, original, reader_ms, reader_out, records):
    check = sha(raw)
    if sha(image.read_bytes()) != check:
        raise ValueError("Reader changed the input")
    folder = image.parent / "phase3"
    started = time.perf_counter()
    baseline = carve(image, folder)
    baseline_ms = elapsed(started)
    if baseline["source_sha256"] != check or sha(image.read_bytes()) != check:
        raise ValueError("Baseline source mismatch")
    other = photo(image, raw, header, original)
    if sha(image.read_bytes()) != check:
        raise ValueError("PhotoRec changed the input")
    return [
        assess(reader_out, records, raw, header, original, reader_ms),
        assess(folder, baseline["outputs"], raw, header, original, baseline_ms),
        other,
    ]
