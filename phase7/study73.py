"""Single-image integrity trial. Only the scorer has originals or labels."""

import argparse
import json
import random
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from baseline.carve import scan_offset
from benchmark.photos import digest
from benchmark.pilot import save
from benchmark.volume import BLOCK, allocated, bitmap, format_volume
from phase4.fixtures import scattered
from phase6.protect import PREFIX, SIZE, protect, restore

from .calibrate73 import TEST
from .fixtures import verified
from .photos73 import SEED
from .run import measure
from .score import check_damage, truth_for, verify_files


def original(keys, photo):
    key = photo["sha256"]
    return verified(keys / (key + ".jpg"), key)


def damage(data):
    rng = random.Random(f"{SEED}/{digest(data)}")
    return rng.randrange(
        max(scan_offset(data), BLOCK), len(data) - 2
    ), 1 << rng.randrange(8)


def change(data, offset, mask):
    b = bytearray(data)
    b[offset] ^= mask
    return bytes(b)


def observations(image, keys, dest, mode, public=None):
    before = digest(image.read_bytes())
    timing = measure(image, keys, dest, mode, public)
    if "failure" in timing or digest(image.read_bytes()) != before:
        raise ValueError(f"Reader failure or modified input at {dest}")
    name = "observations.json" if mode == "screen73" else "report.json"
    return json.loads((dest / "files" / name).read_bytes())


def screen(folder, keys, photos):
    rows = []
    inputs = {"clean": bytearray(), "single": bytearray()}
    for photo in photos:
        data = original(keys, photo)
        off, mask = damage(data)
        changed = change(data, off, mask)
        rows.append(
            {
                "ref": digest(data),
                "offset": off,
                "mask": mask,
                "changed": digest(changed),
            }
        )
        for arm, blob in (("clean", data), ("single", changed)):
            inputs[arm].extend(len(blob).to_bytes(4, "big") + blob)
    for arm, packed in inputs.items():
        stream = folder / (arm + ".bin")
        stream.write_bytes(packed)
        obs = observations(stream, keys, folder / arm, "screen73")
        for row, result in zip(rows, obs, strict=True):
            row[arm] = result
    return rows


def signed(folder, template, keys, photos):
    private = Ed25519PrivateKey.generate()
    public = private.public_key()
    wrong = Ed25519PrivateKey.generate().public_key()
    pub = folder / "trusted.pub"
    pub.write_bytes(public.public_bytes_raw())
    raw = bytearray(template.read_bytes())
    bits = bitmap(template)
    image = folder / "protected.img"
    cursor = 1
    rows = {}
    for photo in photos:
        data = original(keys, photo)
        off, mask = damage(data)
        sealed = protect(data, private)
        at = sealed.index(PREFIX)
        if at >= off:
            raise ValueError("Expected damage after record")
        control, proof = restore(sealed, public)
        changed = change(sealed, off + SIZE, mask)
        negatives = {}
        for title, blob, trust in [
            ("wrong_key", sealed, wrong),
            ("two_bits", change(sealed, off + SIZE, 3), public),
            ("record_damage", change(sealed, at + SIZE - 1, 1), public),
        ]:
            try:
                restore(blob, trust)
            except ValueError:
                negatives[title] = True
            else:
                negatives[title] = False
        count = (len(sealed) + BLOCK - 1) // BLOCK
        while cursor + count <= len(raw) // BLOCK and any(
            allocated(bits, c) for c in range(cursor, cursor + count)
        ):
            cursor += 1
        start = cursor * BLOCK
        if start + len(changed) > len(raw):
            raise ValueError("No contiguous extent")
        raw[start : start + len(changed)] = changed
        rows[start] = {
            "header": start,
            "ref": digest(data),
            "offset": off,
            "mask": mask,
            "stored": digest(changed),
            "intact_control": control == data
            and proof["status"] == "verified_original",
            "refused": negatives,
            "export": None,
        }
        cursor += count + 1
    del private
    image.write_bytes(raw)
    dest = folder / "result"
    report = observations(image, keys, dest, "signed", pub)
    fingerprint = digest(public.public_bytes_raw())
    if report["source_sha256"] != digest(raw) or report["key_sha256"] != fingerprint:
        raise ValueError("Wrong signed input")
    names = {"report.json"}
    for result in report["outputs"]:
        h = result["header"]
        if h not in rows or rows[h]["export"] or result["name"] != f"{h:012x}.jpg":
            raise ValueError("Unknown or duplicate signed export")
        row = rows[h]
        value = verified(dest / "files" / result["name"], result["original_sha256"])
        if (
            result["input_sha256"] != row["stored"]
            or result["key_sha256"] != fingerprint
        ):
            raise ValueError("Untraceable signature report")
        row["export"] = result
        row["exact"] = value == original(keys, {"sha256": row["ref"]})
        names.add(result["name"])
    if names != {p.name for p in (dest / "files").iterdir()}:
        raise ValueError("Undeclared signed export")
    return list(rows.values())


def fragmented(folder, template, keys, photos, seed):
    clean = scattered(template, folder, keys, photos, seed, variable=True)
    image = folder / clean["name"]
    bits = bitmap(image)
    raw = bytearray(verified(image, clean["image_sha256"]))
    targets = []
    for t, p in zip(clean["targets"], photos, strict=True):
        off, mask = damage(original(keys, p))
        i, j = divmod(off, BLOCK)
        raw[t["clusters"][i] * BLOCK + j] ^= mask
        targets.append(dict(t, damaged=[i]))
    damaged = folder / "damage.img"
    damaged.write_bytes(raw)
    pairs = {}
    for arm, path, entry in [
        ("clean", image, clean),
        ("single", damaged, {"targets": targets}),
    ]:
        raw = path.read_bytes()
        truth = truth_for(keys, photos, entry)
        check_damage(raw, bits, truth, "single" if arm == "single" else "variable")
        dest = folder / arm
        report = observations(path, keys, dest, "forensic")
        rows = report["outputs"]
        counts, _, outcomes = verify_files(
            dest / "files", raw, bits, rows, truth, "review"
        )
        for item, r in zip(outcomes, rows, strict=True):
            if r["status"] == "review":
                ref = truth.get(r["header"], (None, None))[0]
                item["old"] = r["forensics"]["prior_warning"]
                item["content_exact"] = (dest / "files" / r["name"]).read_bytes() == ref
                item["sha256"] = r["sha256"]
                item["detail"] = r["forensics"]
        pairs[arm] = {
            "counts": dict(counts),
            "outcomes": outcomes,
            "source": digest(raw),
            "references": {str(h): digest(d) for h, (d, _) in truth.items()},
        }
    return pairs


def one(job):
    kind, src, index, keys, template, photos, root = job
    tag = f"{kind}-{src}-{index:02d}"
    folder = root / tag
    folder.mkdir()
    if kind == "fragmented":
        rows = fragmented(folder, template, keys, photos, f"{SEED}/{tag}")
    elif kind == "screen":
        rows = screen(folder, keys, photos)
    elif kind == "signed":
        rows = signed(folder, template, keys, photos)
    else:
        raise ValueError(kind)
    save(folder / "scores.json", rows)
    return tag


def run(trial, out, jobs):
    keys = trial / "private"
    groups = json.loads(verified(keys / "test.json", TEST))
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    template = out / "blank.img"
    format_volume(template)
    batch = []
    for kind, step, limit in [
        ("fragmented", 8, 16),
        ("screen", 30, 120),
        ("signed", 10, 120),
    ]:
        for src, photos in groups.items():
            for i in range(0, min(limit, len(photos)), step):
                batch.append(
                    (kind, src, i // step, keys, template, photos[i : i + step], out)
                )
    with ProcessPoolExecutor(jobs) as pool:
        names = list(pool.map(one, batch))
    save(out / "runs.json", names)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("trial", "out"):
        p.add_argument(name, type=Path)
    p.add_argument("--jobs", type=int, default=2)
    run(**vars(p.parse_args()))
