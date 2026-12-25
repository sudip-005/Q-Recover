"""Lightweight CPU inference. Checkpoints contain numeric arrays only."""

import numpy as np

METHODS = ("layout", "content", "boost", "mlp", "gnn")


def inputs(g, weights):
    return tuple(
        np.clip((g[k] - weights[k + "_mean"]) / weights[k + "_scale"], -5, 5)
        for k in ("x", "attr")
    )


def mean_by_index(values, indices, n):
    sums = np.zeros((n, values.shape[1]), dtype=np.float32)
    np.add.at(sums, indices, values)
    return sums / np.maximum(1, np.bincount(indices, minlength=n))[:, None].astype(
        np.float32
    )


def neural(x, e, edges, w):
    src, dst = edges

    def linear(name, a):
        return a @ w[name + ".weight"].T + w[name + ".bias"]

    h = np.tanh(linear("encode", x))
    for layer in range(int(w["depth"])):
        key = f"layers.{layer}."
        msg = np.tanh(linear(key + "message", np.column_stack((h[src], h[dst], e))))
        joint = np.column_stack(
            (h, mean_by_index(msg, dst, len(x)), mean_by_index(msg, src, len(x)))
        )
        h = h + np.tanh(linear(key + "update", joint))
    a = np.column_stack((h[src], h[dst], np.abs(h[src] - h[dst]), e))
    return linear("out", np.tanh(linear("hidden", a))).ravel()


def trees(features, w):
    values = np.full(len(features), float(w["base"]))
    row = np.arange(len(features))
    for tree in w["nodes"]:
        idx = np.zeros(len(features), dtype=np.int64)
        for _ in range(int(w["levels"])):
            _v, feature, cut, left, right = tree[idx].T
            idx = np.where(
                features[row, feature.astype(int)] <= cut, left, right
            ).astype(int)
        values += tree[idx, 0]
    return values


def score(g, method, weights=None):
    s, t = g["edges"]
    e = g["attr"]
    stop = s == t
    if method in ("layout", "content"):
        if method == "layout":
            value = -e[:, 1] - 0.75 * e[:, 2]
            return np.where(stop, -8.0, value)
        value = (
            -e[:, 5]
            - e[:, 6]
            - 0.05 * e[:, 7]
            - 0.3 * e[:, 8]
            - 8 * e[:, 10]
            + 3 * e[:, 11]
            - 0.2 * e[:, 12]
        )
        return np.where(stop, np.where(g["x"][s, 1], 1.0, -6.0), value)
    x, a = inputs(g, weights)
    if method == "boost":
        return trees(np.column_stack((x[s], x[t], np.abs(x[s] - x[t]), a)), weights)
    if method not in ("gnn", "mlp"):
        raise ValueError("Unknown scorer")
    return neural(x, a, g["edges"], weights)


def ranking(g, y, values):
    """Score whole action lists before beam pruning. A stop competes for rank."""
    counts = {
        "joins": 0,
        "top1": 0,
        "top5": 0,
        "premature": 0,
        "missing": 0,
        "continued": 0,
        "ends": 0,
        "end_errors": 0,
    }
    s, t = g["edges"]
    for node in np.unique(s[y > 0]):
        rows = np.flatnonzero(s == node)
        ordered = rows[np.argsort(-values[rows], kind="stable")]
        kind = int(y[rows].max())
        best = ordered[0]
        if kind == 1:
            counts["joins"] += 1
            counts["top1"] += int(y[best] > 0)
            counts["top5"] += int(any(y[ordered[:5]]))
            counts["premature"] += int(s[best] == t[best])
        else:
            counts["missing" if kind == 3 else "ends"] += 1
            counts["continued" if kind == 3 else "end_errors"] += int(
                s[best] != t[best]
            )
    return counts
