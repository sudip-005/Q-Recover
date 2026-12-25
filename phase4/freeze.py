"""Select the two development trials on validation, then pin the comparison."""

import argparse
import json
import platform
import shutil
from collections import Counter, defaultdict
from importlib.metadata import version
from pathlib import Path

import numpy as np

from benchmark.photos import digest
from benchmark.pilot import save

from .evaluate import ALL, TIMEOUT, paired, summary
from .graph import EDGE, LIMIT, NODE
from .reader import SEEDS, STOP, WIDTH, predict
from .scoring import ranking

TRIALS = ("initial", "expanded")
LEARNED = ("boost", "mlp", "gnn")


def load(path):
    return json.loads(path.read_text())


def quality(r):
    # Fewer errors first. Break exact-recovery ties with top-1, then top-5.
    if r["false_complete_rate"] is None or r["false_complete_rate"] > 0.01:
        raise ValueError("Validation error budget violated")
    return (-r["wrong"], r["exact"], r["rank_top1"], r["rank_top5"])


def collect(inputs):
    by_trial = {
        name: load(folder / "records.json") for name, (_, _, folder) in inputs.items()
    }
    results = {
        name: {m: summary(rows) for m, rows in runs.items()}
        for name, runs in by_trial.items()
    }

    def ids(rows):
        return [(r["group"], r["case"], r["volume"], r["graph"]) for r in rows]

    ref = ids(by_trial["initial"]["gnn"])
    if not ref or any(
        ids(runs[m]) != ref
        for runs in by_trial.values()
        for m in ALL
        if m != "baseline"
    ):
        raise ValueError("Unpaired validation volumes or graphs")
    choice = {m: max(TRIALS, key=lambda t: quality(results[t][m])) for m in LEARNED}
    records = {m: by_trial[choice.get(m, "initial")][m] for m in ALL}
    return choice, results, records


def dev_scores(graphs, weights, method):
    # Score every training group, including previously difficult negatives.
    by = defaultdict(Counter)
    for item in load(graphs / "train/index.json"):
        path = graphs / "train" / item["name"]
        with np.load(path / "graph.npz", allow_pickle=False) as f:
            g = dict(f)
        y = np.load(path / "labels.npy", allow_pickle=False)
        counts = ranking(g, y, predict(g, method, weights))
        by["all"].update(counts)
        by[item["group"].split("-")[0]].update(counts)
    return by


def freeze(seal, inputs, out):
    choice, results, records = collect(inputs)
    models = out / "models"
    models.mkdir(parents=True, exist_ok=False)
    development = {}
    for name, (graphs, weights, _) in inputs.items():
        save(out / f"{name}-training.json", load(weights / "training.json"))
        development[name] = {}
        for split in ("train", "validation"):
            index = graphs / split / "index.json"
            rows = load(index)
            counts = defaultdict(Counter)
            for r in rows:
                key = r["group"].split("-")[0] + "/" + r["case"]
                counts[key].update(r["counts"])
                counts[key].update(images=1, nodes=r["nodes"], actions=r["actions"])
            development[name][split] = {
                "index_sha256": digest(index.read_bytes()),
                "volumes": len(rows),
                "groups": len({r["group"] for r in rows}),
                "by_source_and_case": dict(counts),
            }
    if development["initial"]["validation"] != development["expanded"]["validation"]:
        raise ValueError("Validation set changed")
    train = {}
    for method, trial in choice.items():
        graphs, weights, _ = inputs[trial]
        for seed in [42] if method == "boost" else SEEDS:
            shutil.copyfile(
                weights / f"{method}{seed}.npz", models / f"{method}{seed}.npz"
            )
        train[method] = dev_scores(graphs, models, method)
    save(out / "retrieval.json", development)
    save(
        out / "selection.json",
        {
            "validation": results,
            "selected": choice,
            "selected_train_ranking": train,
            "paired_validation": paired(records),
        },
    )
    save(out / "seal.json", load(seal))
    save(
        out / "freeze.json",
        {
            "reference_commit": "6be07fd2c81277bfc5189d27d7faf14a392c515b",
            "seed": 410923,
            "holdout_seal_sha256": digest(seal.read_bytes()),
            "graph_indexes": {
                name: {k: r["index_sha256"] for k, r in d.items()}
                for name, d in development.items()
            },
            "model_sha256": {
                p.name: digest(p.read_bytes()) for p in sorted(models.glob("*.npz"))
            },
            "scorer_trials": choice,
            "seeds": SEEDS,
            "node_features": NODE,
            "edge_features": EDGE,
            "node_limit": LIMIT,
            "timeout_seconds": TIMEOUT,
            "beam_width": WIDTH,
            "stop_probability": STOP,
            "passes": 2,
            "reader_workers": 6,
            "threads_per_reader": 1,
            "python": platform.python_version(),
            "os": platform.system(),
            "machine": platform.machine(),
            "cpu": next(
                (
                    r.split(":", 1)[1].strip()
                    for r in Path("/proc/cpuinfo").read_text().splitlines()
                    if r.startswith("model name")
                ),
                platform.processor(),
            ),
            "versions": {
                k: version(k)
                for k in (
                    "torch",
                    "torch-geometric",
                    "numpy",
                    "scikit-learn",
                    "Pillow",
                    "dissect.ntfs",
                )
            },
        },
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("seal", type=Path)
    p.add_argument("out", type=Path)
    for t in TRIALS:
        p.add_argument(
            "--" + t,
            nargs=3,
            type=Path,
            required=True,
            metavar=("GRAPHS", "WEIGHTS", "EVAL"),
        )
    a = p.parse_args()
    freeze(a.seal, {t: getattr(a, t) for t in TRIALS}, a.out)
