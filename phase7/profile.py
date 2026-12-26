"""Separate peak-RSS replay. Record timings separately, check byte-identical exports."""

import argparse
import bz2
import json
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from benchmark.pilot import digest, save

from .fixtures import RESULTS, items, verified
from .run import launch


def exports(folder):
    return {
        str(p.relative_to(folder)): digest(p.read_bytes())
        for p in folder.rglob("*")
        if p.is_file()
        and p.suffix.lower() in (".jpg", ".jpeg", ".partial", ".candidate")
    }


def profile(image, keys, tool, base, out):
    with TemporaryDirectory(dir=out) as tmp:
        dest = Path(tmp)
        start = time.monotonic()
        launch(image, keys, dest, tool, profiler=Path(__file__).with_name("rss.py"))
        elapsed = time.monotonic() - start
        peak = dest / ("photorec" if tool in ("photorec", "whole") else "") / "peak.txt"
        row = {
            "tool": tool,
            "peak_kib": int(peak.read_text()),
            "seconds": elapsed,
            "same": base.is_dir() and exports(dest) == exports(base),
        }
        save(out / (base.parent.name + "-" + base.name + ".json"), row)
        print(base.name, row, flush=True)
        if not row["same"]:
            raise ValueError("Profiling replay differs from original")


def run(root, seal, blind, nist, raw_runs, out):
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    sources = json.loads((RESULTS / "nist_sources.json").read_bytes())
    with TemporaryDirectory(dir=out) as tmp:
        image = Path(tmp) / "raw.dd"
        for level in range(6):
            name = f"L{level}_Graphic.dd.bz2"
            image.write_bytes(bz2.decompress(verified(nist / name, sources[name])))
            for tool in ("raw", "whole"):
                profile(image, nist, tool, raw_runs / f"L{level}-{tool}", out)
    for _, image, keys, _, entry in items(root, seal):
        if entry["case"] == "copies":
            continue
        verified(image, entry["image_sha256"])
        for tool in ("review", "baseline", "photorec"):
            profile(image, keys, tool, blind / image.stem / tool, out)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("root", "seal", "blind", "nist", "raw_runs", "out"):
        p.add_argument(key, type=Path)
    run(**vars(p.parse_args()))
