"""Extra photo memorization check on new layouts of known training groups."""

import argparse
import json
import random
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from benchmark.followup import SPLITS
from benchmark.photos import digest
from benchmark.pilot import save
from benchmark.robust import make_group
from benchmark.volume import format_volume
from phase4.data import PROJECT, isolated
from phase4.evaluate import check
from phase4.fixtures import groups, scattered, verify_groups
from phase4.prefix_eval import verify

from .fixtures import CASES, PER_SOURCE, SEED, damaged
from .reader import MODELS


def familiar(job):
    src, j, folder, photos, output = job
    keys = folder / "private"
    group = f"{src}-{j}"
    rows = []
    with TemporaryDirectory(dir=output) as tmp:
        tmp = Path(tmp)
        blank = tmp / "blank.img"
        format_volume(blank)
        g = make_group(
            blank, keys, tmp, photos, j, src + ".tgz", seed_id=SEED, cases=CASES[:3]
        )
        for case in CASES[3:]:
            args = blank, tmp, keys, photos, f"{SEED}/{src}/{j}/{case}"
            e = (
                damaged(*args)
                if case == "mixed_damage"
                else scattered(*args, variable=case == "variable")
            )
            g["images"].append(e)
        for e in g["images"]:
            image = tmp / e["name"]
            out = tmp / image.stem
            out.mkdir()
            cmd = isolated(image, out, keys) + [
                "--ro-bind",
                str(PROJECT / "phase5"),
                "/phase5",
                "--ro-bind",
                str(MODELS.resolve()),
                "/models",
                sys.executable,
                "-B",
                "-m",
                "phase5.reader",
                "/volume.img",
                "/out/files",
                "--models",
                "/models",
                "--method",
                "beam",
                "--regime",
                "calls",
            ]
            subprocess.run(cmd, check=True, timeout=300, stdin=subprocess.DEVNULL)
            rows.append(check((group, image, keys, photos, e), out / "files", "beam"))
    save(output / (group + ".json"), rows)
    return group


def run(index, roots, output, jobs):
    verify(MODELS)
    lock = json.loads((MODELS.parent / "lock.json").read_text())
    if digest(index.read_bytes()) != lock["indexes"]["train"]:
        raise ValueError("Training index changed")
    train = {(r["group"], r["name"]) for r in json.loads(index.read_text())}
    work = []
    for src in SPLITS:
        pool = []
        for n, root in enumerate(roots):
            for _, i, g in groups(root, [src]):
                group = f"{src}-extra{n - 1}-{i}" if n else f"{src}-{i}"
                if not n and i == 30:
                    continue
                if not any(
                    (group, Path(e["name"]).stem) in train
                    for e in g["images"]
                    if e["case"] == "sector"
                ):
                    raise ValueError("Unexpected group")
                pool.append((root, g["photos"]))
        if len(pool) != 19:
            raise ValueError("Incomplete training pool")
        for k, (root, photos) in enumerate(
            random.Random(f"known/{SEED}/{src}").sample(pool, PER_SOURCE // 10)
        ):
            work.append((src, 10 * k, root, photos, output))
    verify_groups([{"photos": p, "images": []} for _, _, _, p, _ in work])
    output.mkdir(parents=True, mode=0o700, exist_ok=False)
    with ProcessPoolExecutor(jobs) as pool:
        for group in pool.map(familiar, work):
            print(group, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("index", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("roots", nargs=5, type=Path)
    p.add_argument("--jobs", type=int, default=2)
    run(**vars(p.parse_args()))
