"""Generate the self-contained Studio. All portable outcomes come from the original reader."""

import argparse
import base64
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from phase8.tables import RESULTS

from .backend.engine import LEVELS, NAMES, Volume, file_info, sample, weights

FRONTEND = Path(__file__).resolve().parent / "frontend"
# The live service and offline builder use exactly the same script order.
BUNDLES = {
    "style.css": ("style.css",),
    "showcase.css": ("showcase.css",),
    "disk.js": ("9.2-virtual-disk/disk.js",),
    "network.js": ("9.4-gnn-explorer/network.js",),
    "studio.js": (
        "9.1-dashboard/studio.js",
        "9.3-deletion-and-damage/controls.js",
        "9.2-virtual-disk/fragments.js",
        "9.4-gnn-explorer/inspector.js",
        "9.1-dashboard/session.js",
    ),
    "presentation.js": ("presentation.js",),
    "race.js": ("9.5-reader-comparison/race.js",),
    "playbacks.js": (
        "9.7-recovery-path/path.js",
        "9.5-reader-comparison/playback.js",
    ),
    "integrity.js": ("9.6-integrity-lab/integrity.js",),
    "tour.js": ("9.1-dashboard/tour.js",),
    "wall.js": ("9.8-led-wall/wall.js",),
}


def encode(obj):
    return json.dumps(obj, allow_nan=False, separators=(",", ":")).replace(
        "<", "\\u003c"
    )


def benchmark():
    """Keep historical results separate from new timings and simulated outcomes."""
    text = (RESULTS / "phase8/TABLES.md").read_text(encoding="utf-8")
    readers, solvers = [], []
    for line in text.splitlines():
        if not line.startswith("| "):
            continue
        fields = [x.strip() for x in line.split("|")[1:-1]]
        if fields[0] in ("Q-Recover", "Phase 3", "PhotoRec 7.2"):
            counts = [list(map(int, f.split()[0].split("/"))) for f in fields[1:3]]
            readers.append([fields[0], *counts, int(fields[3])])
        elif fields[0] in (
            "Beam",
            "Greedy",
            "Annealing",
            "Genetic",
            "Quantum-inspired",
        ):
            solvers.append(fields[:2])
    if len(readers) != 3 or len(solvers) != 5:
        raise ValueError("Missing study data")
    return {"readers": readers, "solvers": solvers}


def inputs(v, sources, token=None):
    return {
        "state": v.state,
        "benchmark": benchmark(),
        "samples": [
            dict(file_info(b), name=name)
            for b, name in zip(sources, NAMES, strict=True)
        ],
        "nets": weights(),
        "levels": LEVELS,
        "token": token,
    }


def render(data):
    template = (FRONTEND / "index.html").read_text(encoding="utf-8")
    for marker, paths in BUNDLES.items():
        source = "".join(
            (FRONTEND / path).read_text(encoding="utf-8") for path in paths
        )
        template = template.replace(f"/*{marker}*/", source)
    template = template.replace(
        "FONTDATA", (FRONTEND / "inter.b64").read_text(encoding="utf-8").strip()
    )
    template = template.replace(
        "FONTLICENSE", (FRONTEND / "Inter-LICENSE.txt").read_text(encoding="utf-8")
    )
    return template.replace("/*DATA*/", encode(data))


def record(folder):
    folder.mkdir(exist_ok=False, parents=True)
    sources = [sample(i) for i in range(len(NAMES))]
    with TemporaryDirectory() as tmp:
        volume = Volume(Path(tmp))
        (folder / "base.json").write_text(encode(inputs(volume, sources)))
        for i, b in enumerate(sources):
            for n in range(1, 9):
                for mode, levels in LEVELS.items():
                    for level in levels:
                        key = f"{i}-{n}-{mode}-{level}"
                        trial = volume.simulate(b, n, mode, level)
                        (folder / (key + ".json")).write_text(encode(trial))
                        print(
                            key,
                            [(r["state"], r["exact"]) for r in trial["rows"]],
                            flush=True,
                        )


def bundle(folder, out):
    base = json.loads((folder / "base.json").read_text(encoding="utf-8"))
    base["benchmark"] = benchmark()
    traces = {}
    pool = {}
    for i in range(len(NAMES)):
        for n in range(1, 9):
            for mode, levels in LEVELS.items():
                for level in levels:
                    key = f"{i}-{n}-{mode}-{level}"
                    trace = json.loads(
                        (folder / (key + ".json")).read_text(encoding="utf-8")
                    )
                    sample_info = base["samples"][i]
                    if trace["original"] != sample_info["hash"]:
                        raise ValueError("Sample differs from the recorded input")
                    sample_info["thumbnail"] = trace.pop("thumbnail")
                    trace["output"] = [
                        pool.setdefault(chunk, len(pool)) for chunk in trace["output"]
                    ]
                    traces[key] = trace
    base["pool"] = list(pool)
    raw = encode(traces).encode()
    base["packed"] = base64.b64encode(gzip.compress(raw, mtime=0)).decode()
    with out.open("x", encoding="utf-8") as f:
        f.write(render(base))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    with TemporaryDirectory() as tmp:
        records = Path(tmp) / "records"
        record(records)
        bundle(records, a.out)
