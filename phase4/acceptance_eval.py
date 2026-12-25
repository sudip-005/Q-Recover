"""Rebuild the Phase 4.2 replay and fresh volumes or score a sealed cohort."""

import argparse
import functools
import json
import operator
import random
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from benchmark.followup import SPLITS, exclusions
from benchmark.photos import digest
from benchmark.pilot import save
from benchmark.robust import make_group, select
from benchmark.volume import format_volume

from .data import PROJECT, isolated
from .evaluate import check, summary
from .fixtures import groups, pilot_groups, scattered, verify_groups
from .holdout import SEED as ORIGINAL
from .prefix_eval import verify

AUDIT = 716281
FRESH = 428111
CASES = ("clean", "mixed_shuffle", "sector")


def build(archives, pilot, roots, out, cohort):
    out.mkdir(parents=True, mode=0o700, exist_ok=False)
    keys = out / "private"
    keys.mkdir(mode=0o700)
    template = keys / "blank.img"
    format_volume(template)
    prior = exclusions(roots[0])
    for root in roots[1:]:
        prior.extend(exclusions(root, SPLITS))
    prior.extend(p for g in pilot_groups(pilot) for p in g["photos"])

    def sample(src, seed, n):
        return functools.reduce(
            operator.iadd,
            (
                select(archives / (src + ".tgz"), keys, prior, seed=seed)
                for _ in range(n)
            ),
            [],
        )

    for src in SPLITS:
        sample(src, ORIGINAL, 3)
    if len(prior) != 1015:
        raise ValueError("Incomplete exclusions")
    audit = {src: sample(src, AUDIT, 3) for src in SPLITS}

    def add(src, j, arm, batch, seed):
        pair = f"{src}-{j}"
        folder = out / arm / pair
        folder.mkdir(parents=True)
        g = make_group(
            template, keys, folder, batch, j, src + ".tgz", seed_id=seed, cases=CASES
        )
        for var in (False, True):
            g["images"].append(
                scattered(
                    template, folder, keys, batch, f"{seed}/{pair}/{var}", variable=var
                )
            )
        save(keys / f"{arm}-{pair}.json", g)

    for src in SPLITS:
        if cohort == "fresh":
            photos = sample(src, FRESH, 2)
            for j in range(8):
                add(src, j, "fresh", photos[10 * j : 10 * j + 10], FRESH)
            continue
        pool = [
            (root, g["photos"])
            for n, root in enumerate(roots[:-1])
            for _, i, g in groups(root, [src])
            if n or i != 30
        ]
        for j, (root, batch) in enumerate(
            random.Random(str(AUDIT) + src).sample(pool, 12)
        ):
            for photo in batch:
                name = photo["sha256"] + ".jpg"
                shutil.copyfile(root / "private" / name, keys / name)
            add(src, j, "seen", batch, AUDIT)
            add(src, j, "new", audit[src][10 * j : 10 * j + 10], AUDIT)
    verify_groups([{"photos": prior, "images": []}])
    save(
        out / "seal.json",
        {p.name: digest(p.read_bytes()) for p in sorted(keys.glob("*.json"))},
    )


def score(root, out, reader, jobs):
    keys = root / "private"
    models = PROJECT / "results/phase41/models"
    verify(models)

    def run(item):
        arm, group, photos, e = item
        img = root / arm / group / e["name"]
        folder = out / arm / group / img.stem
        folder.mkdir(parents=True)
        # Use the same weights and scorer for both revisions. Only the reader
        # source mount differs. No answer key is mounted inside Bubblewrap.
        cmd = isolated(img, folder, keys)
        cmd[cmd.index(str(PROJECT / "phase4"))] = str((reader / "phase4").resolve())
        cmd += [
            "--ro-bind",
            str(models),
            "/models",
            sys.executable,
            "-B",
            "-m",
            "phase4.prefix_reader",
            "/volume.img",
            "/out/files",
            "--method",
            "prefix",
            "--models",
            "/models",
        ]
        subprocess.run(cmd, timeout=150, check=True, stdin=subprocess.DEVNULL)
        row = check((group, img, keys, photos, e), folder / "files", "prefix")
        row["split"] = arm
        return row

    items = []
    for name, h in json.loads((root / "seal.json").read_text()).items():
        blob = (keys / name).read_bytes()
        if digest(blob) != h:
            raise ValueError("Manifest changed")
        g = json.loads(blob)
        arm, group = Path(name).stem.split("-", 1)
        items.extend((arm, group, g["photos"], e) for e in g["images"])
    out.mkdir(parents=True, exist_ok=False)
    with ThreadPoolExecutor(jobs) as pool:
        rows = list(pool.map(run, items))
    save(out / "results.json", rows)
    print(summary(rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    create = subs.add_parser("build")
    create.add_argument("cohort", choices=["audit", "fresh"])
    create.add_argument("archives", type=Path)
    create.add_argument("pilot", type=Path)
    create.add_argument("out", type=Path)
    create.add_argument(
        "roots", type=Path, nargs=6, help="b35, four follow-ups in order, data4"
    )
    evaluate = subs.add_parser("score")
    evaluate.add_argument("root", type=Path)
    evaluate.add_argument("out", type=Path)
    evaluate.add_argument("--reader", type=Path, default=PROJECT)
    evaluate.add_argument("--jobs", type=int, default=4)
    args = vars(parser.parse_args())
    command = args.pop("command")
    (build if command == "build" else score)(**args)
