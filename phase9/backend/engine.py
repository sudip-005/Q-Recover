"""Create a disposable free-space fixture, run the unchanged reader, then score it."""

import base64
import io
import lzma
import math
import random
import time
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image

from baseline.carve import foreign, random_residue, scan_offset
from benchmark.volume import BLOCK, SIZE, allocated, bitmap
from phase4.prefix_score import features
from phase5.reader import MODELS, PINNED
from phase6.reader import check_bytes, recover, sha
from recover import validate_jpeg

from .compare import comparison, elapsed, encode_bytes, preloss, signed_check

N = SIZE // BLOCK
NAMES = ("Blue Ridge.jpg", "Solar dunes.jpg", "Polar lights.jpg")
LEVELS = {
    "clean": (0,),
    "flip": (1, 2, 4, 8, 32, 100),
    "overwrite": (5, 10, 25, 50, 75, 100),
}
MAX_UPLOAD = 1024 * 1024


def uri(data):
    return "data:image/jpeg;base64," + base64.b64encode(data).decode()


def sample(index, variant=0):
    """Seeded synthetic JPEG test signals. Different horizons, palettes and noise."""
    rng = np.random.default_rng(9401 + index + variant * 100)
    h, w = 544, 912
    y, x = np.mgrid[:h, :w] / np.array([h, w])[:, None, None]
    sky, haze, sun, ridge, dark = [
        ("29639b", "ffcf9d", "fff2ce", "6687a5", "09233d"),
        ("7e374d", "ffa76c", "ffefa6", "cb6345", "35182f"),
        ("0a183e", "377788", "efffea", "155167", "061329"),
    ][index]

    def rgb(c):
        return np.array(list(bytes.fromhex(c)), dtype=float)

    mix = np.clip(y * 1.75, 0, 1)[..., None]
    image = rgb(sky) * (1 - mix) + rgb(haze) * mix
    if index == 2:
        curtain = np.exp(-((y - 0.32 - 0.115 * np.sin(x * 5) ** 3) ** 2) / 0.018)
        image += (
            curtain[..., None]
            * (
                0.75
                + 0.09 * np.cos(x[..., None] * 120)
                + 0.07 * np.sin(x[..., None] * 455)
            )
            * [0, 186, 108]
        )
        image[rng.random((h, w)) > 0.998] = 230
    else:
        image[
            ((x - (0.73 - 0.48 * index)) * w / h) ** 2 + (y - 0.31) ** 2 < 0.109**2
        ] = rgb(sun)
    for i in range(6):
        u = x * 7 + 1.8 * i + index
        line = 0.46 + i * 0.096 + 0.068 * np.cos(u) + 0.044 * np.sin(u * 1.8)
        if index != 1:
            for freq in [12, 29, 61, 128, 300, 604]:
                line += np.interp(
                    x, np.linspace(0, 1, freq), rng.normal(0, 0.12 / freq**0.45, freq)
                )
        z = i / 5
        image[y > line] = rgb(ridge) * (1 - z) + rgb(dark) * z
    image += rng.normal(0, 6 + index, (h, w, 1))
    s = io.BytesIO()
    Image.fromarray(np.clip(image, 0, 255).astype("uint8")).save(
        s, format="JPEG", quality=91
    )
    return s.getvalue()


def validate(data):
    if not 8 * BLOCK <= len(data) <= MAX_UPLOAD:
        raise ValueError("Select a baseline JPEG between 32 KiB and 1 MiB.")
    with Image.open(io.BytesIO(data), formats=["JPEG"]) as img:
        if (
            img.width * img.height > 4_000_000
            or min(img.size) < 48
            or img.mode not in ("RGB", "L")
        ):
            raise ValueError("Use a grayscale or RGB JPEG up to four megapixels.")
    validate_jpeg(data)
    if len(data) - max(BLOCK, scan_offset(data)) - 2 < 100:
        raise ValueError("Not enough scan bytes")


def thumbnail(data):
    """Only render thumbnails for the original or a complete review candidate."""
    with Image.open(io.BytesIO(data), formats=["JPEG"]) as img:
        if img.width * img.height > 4_000_000:
            return None
        img.thumbnail((440, 270))
        stream = io.BytesIO()
        img.convert("RGB").save(stream, format="JPEG", quality=87)
        return uri(stream.getvalue())


def weights():
    nets = []
    for name, digest in PINNED.items():
        b = (MODELS / name).read_bytes()
        if sha(b) != digest:
            raise ValueError("Incorrect checkpoint")
        with np.load(io.BytesIO(b), allow_pickle=False) as w:
            nets.append({k: v.tolist() for k, v in w.items()})
    return nets


def damage(data, mode, strength):
    if mode not in LEVELS or type(strength) != int or strength not in LEVELS[mode]:
        raise ValueError("Invalid damage setting")
    rng = random.Random(1043)
    changed = bytearray(data)
    faults = set()
    if mode == "flip":
        first = max(BLOCK, scan_offset(data))
        for byte in rng.sample(range(first, len(data) - 2), strength):
            changed[byte] ^= 1 << rng.randrange(8)
            faults.add(byte // BLOCK)
    if mode == "overwrite":
        n = math.ceil(len(data) / BLOCK)
        lost = math.ceil(n * strength / 100)
        for i in range(n - lost, n):
            length = min(BLOCK, len(data) - BLOCK * i)
            changed[i * BLOCK : i * BLOCK + length] = rng.randbytes(length)
            faults.add(i)
    return bytes(changed), sorted(faults)


class Volume:
    """Only the directory supplied by the studio worker is used. No physical disks."""

    def __init__(self, root):
        image = root / "empty.img"
        # Every trial starts from a fresh copy of an empty mkntfs image.
        # Keep the NTFS reader and bitmap checks identical on both platforms.
        with lzma.open(Path(__file__).with_name("blank.ntfs.xz")) as source:
            blank = source.read(SIZE + 1)
        if len(blank) != SIZE or sha(blank) != (
            "e5ab417ddea42c232d42f375709c7d5315785edb3badb0ec075ce3f1865913d5"
        ):
            raise ValueError("Invalid Studio NTFS template")
        with image.open("xb") as output:
            output.write(blank)
        self.bits = bitmap(image)
        self.base = bytearray(blank)
        self.state = [1 if allocated(self.bits, c) else 0 for c in range(N)]
        # Unrelated unallocated JPEG runs force the ranker to evaluate alternatives.
        decoy = sample(1, variant=1)
        for i, c in enumerate((213, 1154, 1890, 2760, 3556)):
            n = 2 + i % 4
            if any(self.state[c : c + n + 1]):
                continue
            self.base[c * BLOCK : (c + n) * BLOCK] = decoy[
                (2 + i) * BLOCK : (2 + i + n) * BLOCK
            ]
            self.state[c : c + n] = [3] * n
        # Patches of unrelated non-JPEG bytes separate the file fragments.
        rng = random.Random(33)
        patches = []
        while len(patches) < 6:
            chunk = rng.randbytes(BLOCK)
            if (
                foreign(chunk)
                and random_residue(chunk)
                and not chunk.startswith(b"\xff\xd8")
            ):
                patches.append(chunk)
        for _ in range(102):
            c = rng.randrange(0, N - 24)
            for k in range(c, c + rng.randint(3, 20)):
                if not self.state[k]:
                    self.base[k * BLOCK : (k + 1) * BLOCK] = rng.choice(patches)
                    self.state[k] = 2

    def layout(self, size, count):
        if type(count) != int or not 1 <= count <= 8:
            raise ValueError("Invalid fragment count")
        n = math.ceil(size / BLOCK)
        spans = []
        busy = [k in (1, 3) for k in self.state]
        for i, goal in enumerate(
            (813, 3214, 1305, 3733, 165, 2861, 1749, 3492)[:count]
        ):
            length = n // count + (i < n % count)
            for c in sorted(range(1, N - length), key=lambda x: abs(x - goal)):
                if not any(busy[c - 1 : c + length + 1]):
                    spans.append([c, length])
                    busy[c : c + length] = [True] * length
                    break
            else:
                raise ValueError("Not enough free clusters")
        return spans

    def simulate(self, original, count, mode, level):
        validate(original)
        signature = preloss(original)
        spans = self.layout(len(original), count)
        blocks = [i for a, n in spans for i in range(a, a + n)]
        payload, faults = damage(original, mode, level)
        raw = self.base.copy()
        for i, b in enumerate(blocks):
            if allocated(self.bits, b):
                raise ValueError("Allocated cluster")
            raw[b * BLOCK : (b + 1) * BLOCK] = payload[
                i * BLOCK : (i + 1) * BLOCK
            ].ljust(BLOCK, b"\0")
        # No source JPEG, location map or original fingerprint is passed to the reader.
        with TemporaryDirectory() as tmp:
            image = Path(tmp) / "deleted.img"
            out = Path(tmp) / "results"
            image.write_bytes(raw)
            image.chmod(0o400)
            started = time.perf_counter()
            report = recover(image, out)
            reader_ms = elapsed(started)
            if (
                report["source_sha256"] != sha(raw)
                or report["threshold"] is not None
                or report["reference_mode"] != "none"
                or report["counts"]["complete"]
            ):
                raise ValueError("Unexpected decision or source")
            with np.load(out / "actions.npz", allow_pickle=False) as g:
                x, msg, to = features(g)
                graph = {
                    "nodes": (g["spans"] // BLOCK).tolist(),
                    "arcs": g["edges"].T.tolist(),
                    "inputs": x.tolist(),
                    "messages": msg.tolist(),
                    "to": to.tolist(),
                    "invalid": g["attr"][:, 10].astype(int).tolist(),
                    "expected": g["values"].tolist(),
                }
            race = comparison(
                image,
                raw,
                blocks[0] * BLOCK,
                original,
                reader_ms,
                out,
                report["outputs"],
            )
            output = []
            proof = None
            used = set()
            rows = []
            for r in report["outputs"]:
                data = b""
                if r["status"] not in ("review", "partial", "rejected"):
                    raise ValueError("Blind acceptance")
                if "name" in r:
                    data = (out / r["name"]).read_bytes()
                    check_bytes(raw, self.bits, r, data, used)
                    if sha(data) != r["sha256"]:
                        raise ValueError("Changed export")
                full = r["status"] == "review"
                if r["header"] == blocks[0] * BLOCK:
                    output = [
                        encode_bytes(data[i : i + BLOCK])
                        for i in range(0, len(data), BLOCK)
                    ]
                    if full:
                        proof = signed_check(signature, data)
                        if proof.get("restored") and proof["restored"] != sha(original):
                            raise ValueError("Invalid signed result")
                exact = full and data == original
                preview = thumbnail(data) if full and not exact else None
                rows.append(
                    {
                        "cluster": r["header"] // BLOCK,
                        "state": r["status"],
                        "exact": exact,
                        "preview": preview,
                        "different": sum(
                            a != b for a, b in zip(data, original, strict=False)
                        )
                        + abs(len(original) - len(data))
                        if full
                        else None,
                        "warning": bool(r.get("warning")),
                        "size": len(data),
                        "prefix": bool(data and original.startswith(data)),
                        "reason": r["reason"],
                        "extents": r["extents"],
                        "hash": sha(data) if data else None,
                        "calls": r["beam"]["evaluations"],
                    }
                )
            return {
                "race": race,
                "output": output,
                "proof": proof,
                "runs": spans,
                "faults": [blocks[i] for i in faults],
                "graph": graph,
                "original": sha(original),
                "thumbnail": thumbnail(original),
                "source": sha(raw),
                "payload": sha(payload),
                "rows": rows,
            }


def file_info(data):
    validate(data)
    return {"size": len(data), "hash": sha(data), "url": uri(data)}
