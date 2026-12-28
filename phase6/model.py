"""Low-capacity, whole-file estimates conditional on the measured workload mix."""

import math

import numpy as np

from .features import FEATURES

POLICY = "beam-512-v1"
CUTS = (0.95, 0.96, 0.97, 0.98, 0.99, 0.995, 0.999)


def matrix(records):
    if any(set(x) != set(FEATURES) for x in records):
        raise ValueError("Unexpected confidence feature")
    a = np.asarray([[x[k] for k in FEATURES] for x in records], dtype=float).reshape(
        -1, len(FEATURES)
    )
    if not np.isfinite(a).all():
        raise ValueError("Non-finite feature")
    return a


def sigmoid(logits):
    return 1 / (1 + np.exp(-np.clip(logits, -30, 30)))


def train(x, y, penalty):
    """Ridge logistic regression with a free intercept. None selects a constant."""
    if len(y) != len(x) or set(y.tolist()) != {0, 1}:
        raise ValueError("Both exact and incorrect candidates required")
    mean = x.mean(axis=0)
    std = x.std(axis=0)
    std[std < 1e-8] = 1.0
    z = np.column_stack([np.ones(len(y)), np.clip((x - mean) / std, -5, 5)])
    w = np.zeros(z.shape[1])
    w[0] = math.log((sum(y) + 0.5) / (len(y) - sum(y) + 0.5))
    if penalty is not None:
        reg = penalty * np.eye(len(w))
        reg[0, 0] = 0
        for _ in range(100):
            p = sigmoid(z @ w)
            h = (z.T * (p * (1 - p))) @ z + reg
            step = np.linalg.solve(h, z.T @ (p - y) + reg @ w)
            w -= step
            if np.max(np.abs(step)) < 1e-9:
                break
        else:
            raise ValueError("Fit failed to converge")
    return {
        "policy": POLICY,
        "features": list(FEATURES),
        "mean": mean.tolist(),
        "std": std.tolist(),
        "weights": w.tolist(),
        "penalty": penalty,
    }


def estimate(model, x):
    if model["features"] != list(FEATURES) or model["policy"] != POLICY:
        raise ValueError("Incompatible estimator")
    mu, s, w = (np.array(model[k], float) for k in ("mean", "std", "weights"))
    n = len(FEATURES)
    if (
        mu.shape != (n,)
        or s.shape != (n,)
        or w.shape != (n + 1,)
        or np.any(s <= 0)
        or not np.isfinite(np.r_[mu, s, w]).all()
    ):
        raise ValueError("Corrupt model")
    x = np.asarray(x, dtype=float)
    if x.ndim != 2 or x.shape[1] != n or not np.isfinite(x).all():
        raise ValueError("Invalid estimator inputs")
    logits = np.clip((x - mu) / s, -5, 5) @ w[1:] + w[0]
    if not np.isfinite(logits).all():
        raise ValueError("Non-finite model output")
    return sigmoid(logits)


def choose_cut(prob, y, groups):
    prob, y, groups = map(np.asarray, (prob, y, groups))
    if (
        prob.ndim != 1
        or prob.shape != y.shape
        or prob.shape != groups.shape
        or not np.isfinite(prob).all()
        or np.any((prob < 0) | (prob > 1))
        or not np.isin(y, [0, 1]).all()
    ):
        raise ValueError("Invalid validation labels, scores or groups")
    stats = []
    selected = None
    for cut in CUTS:
        use = prob >= cut
        n = int(use.sum())
        bad = int(np.sum(y[use] == 0))
        count = len(set(groups[use]))
        eligible = n >= 50 and count >= 8 and 100 * bad <= n
        if selected is None and eligible:
            selected = cut
        stats.append(
            {
                "threshold": cut,
                "accepted": n,
                "errors": bad,
                "groups": count,
                "eligible": eligible,
            }
        )
    return selected, stats


def accepted(p, threshold):
    if (
        not math.isfinite(p)
        or not 0 <= p <= 1
        or (threshold is not None and threshold not in CUTS)
    ):
        raise ValueError("Invalid decision")
    return threshold is not None and p >= threshold
