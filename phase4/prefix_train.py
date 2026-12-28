"""Matched split, successor loss, optimizer and seeds for both prefix rankers."""

import argparse
import copy
import random
from pathlib import Path

import numpy as np
import torch
from torch import nn

from benchmark.pilot import save

from .prefix_score import FEATURES, METHODS, SEEDS, features, forward
from .scoring import ranking
from .splits import separate, unique_examples
from .train import loss, read

EPOCHS = 28
CHANNELS = 8


class PrefixRanker(nn.Module):
    def __init__(self, propagate):
        super().__init__()
        # Both models see the same local decoder evidence. Only the GNN
        # sends messages from compatible future transitions to earlier links.
        self.send = nn.Linear(4, CHANNELS) if propagate else None
        self.hidden = nn.Linear(len(FEATURES) + (CHANNELS if propagate else 0), 24)
        self.drop = nn.Dropout(0.1)
        self.out = nn.Linear(24, 1)

    def forward(self, a, msg, to):
        if self.send is not None:
            sent = self.send(msg).relu()
            agg = a.new_zeros((len(a), CHANNELS))
            agg = agg.scatter_reduce(0, to[:, None].expand_as(sent), sent, "amax")
            a = torch.cat((a, agg), dim=1)
        return self.out(self.drop(self.hidden(a).relu())).flatten()


def convert(rows):
    return [
        tuple(torch.from_numpy(v) for v in (*features(g), g["edges"][0], y))
        for g, y in rows
    ]


def batches(rows, size=12):
    for start in range(0, len(rows), size):
        batch = rows[start : start + size]
        a, msg, to, s, y = zip(*batch, strict=True)
        offsets = np.cumsum([0] + [len(x) for x in a[:-1]])
        nodes = np.cumsum([0] + [int(src.max()) + 1 for src in s])
        links = torch.cat([k + int(i) for k, i in zip(to, offsets, strict=True)])
        src = torch.cat([k + int(i) for k, i in zip(s, nodes[:-1], strict=True)])
        yield (torch.cat(a), torch.cat(msg), links), src, torch.cat(y), int(nodes[-1])


def fit(train, validation, method, seed):
    torch.manual_seed(seed)
    rng = random.Random(seed)
    model = PrefixRanker(method == "prefix")
    opt = torch.optim.AdamW(model.parameters(), lr=0.008, weight_decay=0.01)
    best = float("inf")
    history = []
    for epoch in range(EPOCHS):
        rng.shuffle(train)
        model.train()
        costs = []
        for f, src, y, n in batches(train):
            opt.zero_grad()
            value = loss(model(*f), src, y, n)
            value.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 2.0)
            opt.step()
            costs.append(value.item())
        model.eval()
        with torch.no_grad():
            values = [
                (loss(model(*f), src, y, n).item(), len(torch.unique(src[y > 0])))
                for f, src, y, n in batches(validation)
            ]
            score = sum(v * m for v, m in values) / sum(m for _, m in values)
        history.append([float(np.mean(costs)), score])
        if not np.isfinite(score):
            raise ValueError("Non-finite validation loss")
        if score < best - 1e-4:
            best = score
            chosen = epoch
            weights = copy.deepcopy(model.state_dict())
        elif epoch - chosen >= 5:
            break
    model.load_state_dict(weights)
    return model, {"best_epoch": chosen + 1, "losses": history}


def run(root, out):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    train, ti = read(root / "train")
    val, vi = read(root / "validation")
    separate(ti, vi)
    train=unique_examples(train,ti)
    val=unique_examples(val,vi)
    train_t = convert(train)
    val_t = convert(val)
    out.mkdir(parents=True, exist_ok=False)
    history = {}
    for seed in SEEDS:
        for method in METHODS:
            name = method + str(seed)
            model, log = fit(train_t.copy(), val_t, method, seed)
            w = {k: v.numpy() for k, v in model.state_dict().items()}
            counts = {}
            with torch.no_grad():
                for (g, y), t in zip(val, val_t, strict=True):
                    portable = forward(features(g), w)
                    np.testing.assert_allclose(
                        portable, model(*t[:3]).numpy(), rtol=1e-5, atol=1e-4
                    )
                    for k, v in ranking(g, y, portable).items():
                        counts[k] = counts.get(k, 0) + v
            np.savez_compressed(out / (name + ".npz"), **w)
            history[name] = {**log, "validation": counts}
            save(out / "training.json", history)
            print(name, log["best_epoch"], counts, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    run(a.root, a.out)
