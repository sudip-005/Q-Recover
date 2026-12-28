"""Fit grouped action rankers using development graphs only."""

import argparse
import copy
import json
import random
from collections import Counter
from pathlib import Path

import numpy as np
import torch
from sklearn.ensemble import HistGradientBoostingClassifier
from torch import nn
from torch_geometric.utils import scatter

from benchmark.photos import digest
from benchmark.pilot import save

from .scoring import inputs, ranking, score
from .splits import separate, unique_examples, validate_index

SEEDS = (42, 43, 44)
WIDTH = 16


class Directed(nn.Module):
    def __init__(self, edge_dim):
        super().__init__()
        self.message = nn.Linear(2 * WIDTH + edge_dim, WIDTH)
        self.update = nn.Linear(3 * WIDTH, WIDTH)

    def forward(self, h, e, s, t):
        msg = self.message(torch.cat([h[s], h[t], e], 1)).tanh()
        # Different projections for incoming and outgoing neighborhoods.
        inc = scatter(msg, t, dim=0, dim_size=len(h), reduce="mean")
        out = scatter(msg, s, dim=0, dim_size=len(h), reduce="mean")
        return h + self.update(torch.cat([h, inc, out], 1)).tanh()


class Ranker(nn.Module):
    def __init__(self, node_dim, edge_dim, depth):
        super().__init__()
        self.encode = nn.Linear(node_dim, WIDTH)
        self.layers = nn.ModuleList(Directed(edge_dim) for _ in range(depth))
        self.hidden = nn.Linear(3 * WIDTH + edge_dim, WIDTH)
        self.drop = nn.Dropout(0.15)
        self.out = nn.Linear(WIDTH, 1)

    def forward(self, x, e, edges):
        s, t = edges
        h = self.encode(x).tanh()
        for layer in self.layers:
            h = layer(h, e, s, t)
        a = torch.cat((h[s], h[t], (h[s] - h[t]).abs(), e), 1)
        return self.out(self.drop(self.hidden(a).tanh())).flatten()


def loss(logits, src, y, n):
    """Negative log probability of the entire set of acceptable actions."""
    high = scatter(logits.detach(), src, dim_size=n, reduce="max")
    mass = (logits - high[src]).exp()
    total = scatter(mass, src, dim_size=n)
    positive = scatter(mass * (y > 0), src, dim_size=n)
    valid = scatter((y > 0).float(), src, dim_size=n) > 0
    return (total[valid].log() - positive[valid].clamp_min(1e-30).log()).mean()


def read(folder):
    index = json.loads((folder / "index.json").read_text())
    validate_index(index)
    rows = []
    for info in index:
        path = folder / info["name"]
        for name, ext in [("graph", ".npz"), ("labels", ".npy")]:
            if digest((path / (name + ext)).read_bytes()) != info[name]:
                raise ValueError("Changed graph or labels")
        with np.load(path / "graph.npz", allow_pickle=False) as f:
            g = dict(f)
        y = np.load(path / "labels.npy", allow_pickle=False)
        if (
            len(g["x"]) != info["nodes"]
            or y.shape != (info["actions"],)
            or g["edges"].shape != (2, len(y))
            or len(g["attr"]) != len(y)
            or not np.isin(y, [0, 1, 2, 3]).all()
            or not np.any(y)
            or any(not np.isfinite(a).all() for a in g.values())
        ):
            raise ValueError("Invalid training graph or labels")
        rows.append((g, y))
    return rows, index


def fit_stats(train):
    stats = {}
    for k in ("x", "attr"):
        arr = np.concatenate([g[k] for g, _ in train])
        stats[k + "_mean"] = arr.mean(0, dtype=np.float64).astype(np.float32)
        stats[k + "_scale"] = np.maximum(arr.std(0, dtype=np.float64), 1e-4).astype(
            np.float32
        )
    return stats


def tensors(rows, stats):
    return [
        tuple(torch.from_numpy(a) for a in (*inputs(g, stats), g["edges"], y))
        for g, y in rows
    ]


def batches(rows, step=10):
    for i in range(0, len(rows), step):
        xs, es, edges, ys = zip(*rows[i : i + step])
        starts = np.cumsum([0] + [len(x) for x in xs[:-1]])
        yield (
            torch.cat(xs),
            torch.cat(es),
            torch.cat([e + int(k) for k, e in zip(starts, edges)], 1),
            torch.cat(ys),
        )


def fit(train, val, depth, seed, epochs):
    torch.manual_seed(seed)
    rng = random.Random(seed)
    model = Ranker(train[0][0].shape[1], train[0][1].shape[1], depth)
    opt = torch.optim.AdamW(model.parameters(), lr=0.005, weight_decay=0.01)
    history = []
    best = float("inf")
    for epoch in range(epochs):
        model.train()
        rng.shuffle(train)
        losses = []
        for x, e, edge, y in batches(train):
            opt.zero_grad()
            cost = loss(model(x, e, edge), edge[0], y, len(x))
            cost.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 2.0)
            opt.step()
            losses.append(cost.item())
        model.eval()
        with torch.no_grad():
            value = float(
                np.mean(
                    [
                        loss(model(x, e, edge), edge[0], y, len(x)).item()
                        for x, e, edge, y in batches(val)
                    ]
                )
            )
        history.append([float(np.mean(losses)), value])
        if value < best - 1e-4:
            best = value
            checkpoint = copy.deepcopy(model.state_dict())
            chosen = epoch
        elif epoch - chosen >= 5:
            break
    model.load_state_dict(checkpoint)
    return model, {"best_epoch": chosen + 1, "losses": history}


def boost(train, stats):
    features = []
    labels = []
    weights = []
    for g, y in train:
        x, e = inputs(g, stats)
        s, t = g["edges"]
        valid = np.isin(s, s[y > 0])
        features.append(np.column_stack((x[s], x[t], np.abs(x[s] - x[t]), e))[valid])
        labels.append(y[valid] > 0)
        weights.append(1 / np.bincount(s)[s[valid]])
    # Disable sklearn's default random row validation split.
    model = HistGradientBoostingClassifier(
        max_iter=60,
        max_leaf_nodes=12,
        max_depth=4,
        learning_rate=0.1,
        l2_regularization=2.0,
        random_state=42,
        early_stopping=False,
    )
    model.fit(
        np.concatenate(features),
        np.concatenate(labels),
        sample_weight=np.concatenate(weights),
    )
    # Export numeric arrays. Verify the portable implementation before saving.
    nodes = np.zeros((model.n_iter_, 23, 5))
    for i, (tree,) in enumerate(model._predictors):
        for j, n in enumerate(tree.nodes):
            nodes[i, j] = [
                n["value"],
                n["feature_idx"],
                n["num_threshold"],
                n["left"],
                n["right"],
            ]
            if n["is_leaf"]:
                nodes[i, j, 3:] = j
    return model, dict(
        **stats,
        nodes=nodes,
        levels=np.array(4),
        base=np.array(model._baseline_prediction.item()),
    )


def metrics(rows, method, w):
    return dict(
        sum((Counter(ranking(g, y, score(g, method, w))) for g, y in rows), Counter())
    )


def run(root, out, epochs=30):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    train, ti = read(root / "train")
    val, vi = read(root / "validation")
    separate(ti, vi)
    train=unique_examples(train,ti)
    val=unique_examples(val,vi)
    out.mkdir(parents=True, exist_ok=False)
    stats = fit_stats(train)
    train_t = tensors(train, stats)
    val_t = tensors(val, stats)
    log = {}
    for method in ("layout", "content", "boost", "mlp", "gnn"):
        for seed in SEEDS if method in ("mlp", "gnn") else [42]:
            tag = method + str(seed)
            log[tag] = {}
            w = None
            if method == "boost":
                model, w = boost(train, stats)
            elif method in ("mlp", "gnn"):
                depth = 2 if method == "gnn" else 0
                model, log[tag] = fit(train_t.copy(), val_t, depth, seed, epochs)
                w = {
                    **stats,
                    "depth": np.array(depth),
                    **{k: v.detach().numpy() for k, v in model.state_dict().items()},
                }
            if w is not None:
                for (g, _), (x, e, edge, _) in zip(val, val_t, strict=True):
                    s, t = edge
                    if method == "boost":
                        ref = model.decision_function(
                            torch.cat((x[s], x[t], (x[s] - x[t]).abs(), e), 1).numpy()
                        )
                    else:
                        with torch.no_grad():
                            ref = model(x, e, edge).numpy()
                    np.testing.assert_allclose(score(g, method, w), ref, atol=1e-4)
                np.savez_compressed(out / (tag + ".npz"), **w)
            log[tag].update(
                train=metrics(train, method, w), validation=metrics(val, method, w)
            )
            print(tag, log[tag].get("best_epoch"), log[tag]["validation"], flush=True)
            save(out / "training.json", log)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("graphs", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    run(a.graphs, a.out)
