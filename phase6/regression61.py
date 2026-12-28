"""Replay the integrated reader in both modes after the metadata safeguard."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from benchmark.pilot import save

from .catalog import make_index, sha
from .collect import RESULTS as EARLIER
from .fixtures import cohort
from .fixtures61 import RESULTS, items
from .reader import recover


def verify(item):
    _group, image, keys, photos, entry = item
    paths = [keys / (p["sha256"] + ".jpg") for p in photos]
    refs = {
        t["clusters"][0] * 4096: p.read_bytes()
        for t, p in zip(entry["targets"], paths, strict=True)
    }
    c = Counter()
    with TemporaryDirectory() as d:
        root = Path(d)
        blind = recover(image, root / "blind")
        if blind["counts"]["complete"]:
            raise ValueError("Unexpected automatic approval")
        for r in blind["outputs"]:
            if r["status"] == "review":
                exact = r["sha256"] == sha(refs[r["header"]])
                c["blind_exact" if exact else "blind_wrong"] += 1
                if r.get("warning"):
                    c["warn_exact" if exact else "warn_wrong"] += 1
                    if r["reason"] == "metadata_anomaly":
                        c["metadata_exact" if exact else "metadata_wrong"] += 1
        path = root / "index.json"
        path.write_bytes(make_index(paths))
        report = recover(image, root / "indexed", block_index=path)
        if (
            report["source_sha256"] != entry["image_sha256"]
            or blind["source_sha256"] != entry["image_sha256"]
        ):
            raise ValueError("Changed input or mismatched releases")
        for r in report["outputs"]:
            ref = refs.get(r["header"], b"")
            c[r["status"]] += 1
            if r["reason"] == "indexed_metadata":
                c["relinked"] += 1
            if r["status"] == "rejected":
                continue
            for p in r.get("parts", [r]):
                a = p.get("file_offset", 0)
                data = (root / "indexed" / p["name"]).read_bytes()
                if (
                    not data
                    or data != ref[a : a + len(data)]
                    or sha(data) != p["sha256"]
                ):
                    raise ValueError("Export differs from original")
                if r["status"] == "complete":
                    if data != ref:
                        raise ValueError("Complete output is short")
                elif "parts" in r:
                    c["range_bytes"] += len(data)
        if sha(image.read_bytes()) != entry["image_sha256"]:
            raise ValueError("Input modified")
    return entry["case"], dict(c)


def run(root, out, previous=None, jobs=4, seal=RESULTS / "seal.json"):
    trials = items(root, "confirmation", seal)
    if previous:
        trials.extend(
            t
            for t in cohort(previous, EARLIER / "seal.json", "test")
            if t[-1]["case"] == "bit_error"
        )
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    stats = defaultdict(Counter)
    with ProcessPoolExecutor(jobs) as pool:
        for i, (k, c) in enumerate(pool.map(verify, trials), 1):
            stats[k].update(c)
            print(i, len(trials), flush=True)
    save(out / "regression.json", dict(stats))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--previous", type=Path)
    p.add_argument("--seal", type=Path, default=RESULTS / "seal.json")
    p.add_argument("--jobs", type=int, default=4)
    run(**vars(p.parse_args()))
