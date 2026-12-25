"""Create a disjoint evaluation without reading the Phase 7 or Caltech reserves."""

import argparse
import json
import random
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from benchmark.followup import SPLITS, exclusions
from benchmark.photos import digest
from benchmark.pilot import save
from benchmark.robust import make_group, select
from benchmark.volume import BLOCK, format_volume
from phase4.acceptance_eval import AUDIT, FRESH, ORIGINAL
from phase4.fixtures import pilot_groups, scattered, verify_groups

SEED = 519037
CASES = ("mixed_shuffle", "sector", "churn", "scatter", "variable", "mixed_damage")
PER_SOURCE = 120
CONFIRM_SEED = 517921
CONFIRM_SIZE = 40


def damaged(template, folder, keys, batch, seed):
    """Only some files are overwritten. Keep their headers and tail portions."""
    e = scattered(template, folder, keys, batch, seed, variable=True)
    rng = random.Random(seed + "/damage")
    image = folder / e["name"]
    raw = bytearray(image.read_bytes())
    for i in rng.sample(range(len(batch)), 4):
        target = e["targets"][i]
        row = target["clusters"]
        k = rng.randrange(1, len(row) - 1)
        length = rng.choice([512, BLOCK])
        start = row[k] * BLOCK + rng.randrange(BLOCK // length) * length
        replacement = rng.randbytes(length)
        if raw[start : start + length] == replacement:
            raise ValueError("Unchanged damage")
        raw[start : start + length] = replacement
        target["damaged"] = [k]
    image.write_bytes(raw)
    return dict(e, case="mixed_damage", image_sha256=digest(raw))


def history(
    archives, pilot, roots, keys, *, include_phase5=True, include_confirmation=True
):
    """Rebuild the exclusion list for future calibration and verification sets."""
    if include_confirmation and not include_phase5:
        raise ValueError("Confirmation must follow Phase 5")
    prior = exclusions(roots[0])
    for root in roots[1:]:
        prior.extend(exclusions(root, SPLITS))
    prior.extend(p for g in pilot_groups(pilot) for p in g["photos"])
    if len(prior) != 775:
        raise ValueError("Incomplete development set")
    for seed, times in ((ORIGINAL, 3), (AUDIT, 3), (FRESH, 2)):
        for src in SPLITS:
            for _ in range(times):
                select(archives / (src + ".tgz"), keys, prior, seed=seed)
    if len(prior) != 1415:
        raise ValueError("Incomplete exclusions")
    for enabled, seed, n in (
        (include_phase5, SEED, PER_SOURCE),
        (include_confirmation, CONFIRM_SEED, CONFIRM_SIZE),
    ):
        if enabled:
            for src in SPLITS:
                for _ in range(n // 40):
                    select(archives / (src + ".tgz"), keys, prior, seed=seed)
    expected = 1415 + 2 * (
        PER_SOURCE * include_phase5 + CONFIRM_SIZE * include_confirmation
    )
    if len(prior) != expected:
        raise ValueError("Incomplete exclusion history")
    verify_groups([{"photos": prior, "images": []}])
    return prior


def build(archives, pilot, roots, out, confirmation=False):
    out.mkdir(parents=True, mode=0o700, exist_ok=False)
    keys = out / "private"
    keys.mkdir(mode=0o700)
    blank = keys / "blank.img"
    format_volume(blank)
    prior = history(
        archives,
        pilot,
        roots,
        keys,
        include_phase5=confirmation,
        include_confirmation=False,
    )
    generate(archives, out, prior, confirmation)


def churn_entry(blank, keys, folder, batch, j, filename, selection):
    """Regenerate only a failed disposable NTFS layout, never replace photos."""
    for attempt in range(3):
        seed = selection if not attempt else f"{selection}/retry{attempt}"
        with TemporaryDirectory(dir=folder) as tmp:
            try:
                g = make_group(
                    blank,
                    keys,
                    Path(tmp),
                    batch,
                    j,
                    filename,
                    seed_id=seed,
                    cases=("churn",),
                )
            except subprocess.CalledProcessError as exc:
                if (
                    attempt == 2
                    or not exc.cmd
                    or exc.cmd[0] != "ntfscp"
                    or b"No space left on device" not in (exc.stderr or b"")
                ):
                    raise
                continue
            e = g["images"][0]
            (folder / e["name"]).hardlink_to(Path(tmp) / e["name"])
            if attempt:
                e["allocation_retry"] = attempt
            return e


def generate(archives, out, prior, confirmation):
    keys = out / "private"
    blank = keys / "blank.img"
    if len(prior) != (1655 if confirmation else 1415):
        raise ValueError("Missing previous photo exclusions")
    selection = CONFIRM_SEED if confirmation else SEED
    per_source = CONFIRM_SIZE if confirmation else PER_SOURCE
    previous = prior.copy()
    groups = []
    for src in SPLITS:
        filename = src + ".tgz"
        photos = []
        for _ in range(per_source // 40):
            photos.extend(select(archives / filename, keys, prior, seed=selection))
        folder = out / "inputs" / src
        folder.mkdir(parents=True)
        for j in range(0, per_source, 10):
            batch = photos[j : j + 10]
            group = make_group(
                blank,
                keys,
                folder,
                batch,
                j,
                filename,
                seed_id=selection,
                cases=CASES[:2],
            )
            group["images"].append(
                churn_entry(blank, keys, folder, batch, j, filename, selection)
            )
            for case in CASES[3:]:
                seed = f"{selection}/{src}/{j}/{case}"
                args = blank, folder, keys, batch, seed
                e = (
                    damaged(*args)
                    if case == "mixed_damage"
                    else scattered(*args, variable=case == "variable")
                )
                group["images"].append(e)
            save(keys / f"{src}-{j}.json", group)
            groups.append(group)
            print(src, j, flush=True)
    verify_groups([{"images": [], "photos": previous}, *groups])
    save(
        out / "seal.json",
        {p.name: digest(p.read_bytes()) for p in sorted(keys.glob("*.json"))},
    )


def cohort(root, seal, *, confirmation=False):
    if seal.read_bytes() != (root / "seal.json").read_bytes():
        raise ValueError("Holdout seal changed")
    index = json.loads(seal.read_text())
    keys = root / "private"
    size = CONFIRM_SIZE if confirmation else PER_SOURCE
    expected = {f"{src}-{j}.json" for src in SPLITS for j in range(0, size, 10)}
    if set(index) != expected:
        raise ValueError("Incomplete or unexpected manifest set")
    batches = []
    items = []
    for src in SPLITS:
        for j in range(0, size, 10):
            name = f"{src}-{j}.json"
            blob = (keys / name).read_bytes()
            if digest(blob) != index[name]:
                raise ValueError("Private manifest changed")
            g = json.loads(blob)
            if tuple(e["case"] for e in g["images"]) != CASES:
                raise ValueError("Missing or reordered workload")
            if len(g["photos"]) != 10 or g["source"] != src + ".tgz":
                raise ValueError("Unexpected photo cohort")
            batches.append(g)
            for e in g["images"]:
                if (
                    len(e["targets"]) != 10
                    or Path(e["name"]).name != e["name"]
                    or not e["name"].endswith(".img")
                ):
                    raise ValueError("Unexpected volume")
                items.append(
                    (
                        f"{src}-{j}",
                        root / "inputs" / src / e["name"],
                        keys,
                        g["photos"],
                        e,
                    )
                )
    verify_groups(batches)
    yield from items


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("archives", "pilot", "out"):
        parser.add_argument(key, type=Path)
    parser.add_argument("roots", nargs=6, type=Path)
    parser.add_argument("--confirmation", action="store_true")
    build(**vars(parser.parse_args()))
