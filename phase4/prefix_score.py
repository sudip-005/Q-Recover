"""Portable scoring for matching edge-local and directed prefix models."""

import hashlib
import io

import numpy as np

SEEDS = (42, 43, 44)
METHODS = ("local", "prefix")
FEATURES = (
    "stop",
    "header",
    "end",
    "target_end",
    "back",
    "nearest",
    "gap",
    "length_delta",
    "hist_delta",
    "entropy_delta",
    "stuff_delta",
    "boundary_delta",
    "tested",
    "open",
    "finished",
    "seam",
    "increase",
    "support",
)


def features(g):
    """No absolute addresses, original sizes, camera tags or dataset statistics."""
    e = g["attr"]
    x = g["x"]
    s, t = g["edges"]
    local = g["local"]
    a = np.column_stack(
        [
            e[:, 0],
            x[s, 0],
            x[s, 1],
            x[t, 1],
            e[:, 2:4],
            e[:, 1] / 5,
            e[:, 4] / 2,
            e[:, 5:7],
            e[:, 7] / 8,
            e[:, 8],
            local[:, :3],
            local[:, 3:5] / 4,
            local[:, 5] / 2,
        ]
    )
    msg = g["message"].copy()
    msg[:, 1:3] /= 4
    msg[:, 3] /= 7
    return np.clip(a, 0, 2), np.clip(msg, 0, 2), g["to"]


def forward(arr, w):
    a, msg, to = arr

    def linear(name, x):
        return x @ w[name + ".weight"].T + w[name + ".bias"]

    if "send.weight" in w:
        sent = np.maximum(0, linear("send", msg))
        received = np.zeros((len(a), sent.shape[1]), dtype=np.float32)
        np.maximum.at(received, to, sent)
        a = np.column_stack([a, received])
    return linear("out", np.maximum(0, linear("hidden", a))).ravel()


def predict(g, method, models, *, expected=None):
    if method not in METHODS:
        raise ValueError("Unknown prefix ranker")
    arr = features(g)
    scores = []
    for seed in SEEDS:
        name = f"{method}{seed}.npz"
        blob = (models / name).read_bytes()
        if expected is not None and hashlib.sha256(blob).hexdigest() != expected.get(
            name
        ):
            raise ValueError("Unexpected checkpoint " + name)
        with np.load(io.BytesIO(blob), allow_pickle=False) as f:
            if ("send.weight" in f.files) != (method == "prefix"):
                raise ValueError("Checkpoint architecture does not match")
            scores.append(forward(arr, dict(f)))
    return np.mean(scores, axis=0)
