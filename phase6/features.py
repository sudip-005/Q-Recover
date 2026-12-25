"""A closed feature list, computed from an accepted file and its search log."""

import io
import math

import numpy as np
from PIL import Image

from baseline import carve as jpeg
from phase5.evidence import candidates

FEATURES = (
    "path_cost",
    "runner_up",
    "margin",
    "log_bytes",
    "runs",
    "stop_cost",
    "open_stop",
    "second_edge",
    "interior_edge",
    "block_jump",
    "color_jump",
    "clipped",
)


def jumps(rgb):
    """Strongest horizontal or vertical discontinuity across JPEG block edges."""
    out = [0.0, 0.0]
    for pixels in (rgb, rgb.transpose(1, 0, 2)):
        if len(pixels) < 10:
            continue
        k = np.arange(8, len(pixels) - 1, 8)
        diff = pixels[k] - pixels[k - 1]
        baseline = (
            np.abs(pixels[k - 1] - pixels[k - 2]) + np.abs(pixels[k + 1] - pixels[k])
        ) / 2
        out[0] = max(out[0], float((np.abs(diff) - baseline).mean(axis=(1, 2)).max()))
        out[1] = max(out[1], float(np.abs(diff.mean(axis=1)).max()))
    return out


def measurements(folder, report):
    evidence = dict(candidates(report))
    logs = {s["header"]: s for s in report["search"]}
    result = {}
    for item in report["outputs"]:
        if item["status"] != "complete":
            continue
        h = item["header"]
        r = evidence[h]
        name = item["name"]
        if name != f"{h:012x}.jpg":
            raise ValueError("Unexpected candidate name")
        data = (folder / name).read_bytes()
        if len(data) != r["candidate_bytes"] or jpeg.continuity(data)[0] != len(data):
            raise ValueError("Candidate failed independent re-decode")
        _, second, _, interior = jpeg.edge_costs(data)
        with Image.open(io.BytesIO(data), formats=["JPEG"]) as photo:
            photo.thumbnail((1024, 1024))
            rgb = np.asarray(photo.convert("RGB"), dtype=np.float32)
        block, color = jumps(rgb)
        clipped = np.mean((rgb < 2) | (rgb > 253))
        risk = logs[h]["max_open_stop"]
        if not 0 <= risk <= 1:
            raise ValueError("Invalid open-prefix stop probability")
        x = [
            math.log1p(-r["score"]),
            float(r["has_runner_up"]),
            math.log1p(r["margin"] or 0),
            math.log(len(data)),
            r["candidate_runs"],
            math.log1p(-r["stop_logp"]),
            risk,
            *map(math.log1p, (second, interior, block, color)),
            float(clipped),
        ]
        if not all(map(math.isfinite, x)):
            raise ValueError("Invalid confidence evidence")
        result[h] = dict(zip(FEATURES, x, strict=True))
    return result
