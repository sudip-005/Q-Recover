"""Detect a persistent DC step starting partway through a JPEG MCU row."""

import io

import numpy as np
from PIL import Image
from PIL.JpegImagePlugin import get_sampling


def step_score(plane, height, width):
    """Cross-row signed residual along a full row of consecutive MCUs.

    A changed DC difference can shift every later block of one component.
    Scan rows meet along a step-shaped edge when this starts inside the row.
    Subtract a local slope and bound the influence of strong lines.
    """
    rows, cols = plane.shape[0] // height, plane.shape[1] // width
    if min(rows, cols) < 5:
        return None
    y = np.arange(height, rows * height, height)

    def sample(d):
        return plane[y + d, : cols * width].astype(np.float32)

    a, b, c, d = sample(-4), sample(-2), sample(1), sample(3)
    edge = c - b - 0.75 * ((b - a) + (d - c))
    scale = 3 + np.abs(b - a) + np.abs(d - c)
    bounded = np.clip(edge / scale, -4, 4)
    averages = bounded.reshape(-1, width).mean(axis=1, dtype=np.float64)
    sums = np.cumsum(np.r_[0.0, averages])
    values = np.abs(sums[cols:] - sums[:-cols]) / cols
    idx = int(values.argmax())
    return float(values[idx]), (idx % cols) * width, (1 + idx // cols) * height


def shift(data):
    with Image.open(io.BytesIO(data), formats=["JPEG"]) as im:
        sampling = get_sampling(im)
        if im.width * im.height > 4_000_000 or im.mode not in ("L", "RGB"):
            return None
        im.draft("YCbCr", im.size)
        if im.mode not in ("L", "YCbCr"):
            return None
        array = np.asarray(im)
    if array.ndim == 2:
        array = array[:, :, None]
    matches = []
    for i in range(array.shape[2]):
        check = step_score(
            array[:, :, i], 16 if sampling == 2 else 8, 16 if sampling in (1, 2) else 8
        )
        if check is not None:
            matches.append((*check, ("Y", "Cb", "Cr")[i]))
    if matches:
        score, x, y, channel = max(matches)
        return {"score": score, "x": x, "y": y, "channel": channel}
    return None


# 97.5% order statistic on the original pilot training photos only.
CUTOFF = 2.038504669599206


def calibrate(pilot):
    import json
    import math

    from .catalog import sha

    keys = pilot / "private"
    rows = json.loads((keys / "manifest.json").read_bytes())["groups"]
    scores = {}
    for g in rows:
        if g["split"] != "train":
            continue
        for p in g["photos"]:
            data = (keys / (p["sha256"] + ".jpg")).read_bytes()
            if sha(data) != p["sha256"]:
                raise ValueError("Changed development photo")
            scores[p["sha256"]] = shift(data)["score"]
    if len(scores) != 210:
        raise ValueError("Incomplete development cohort")
    return sorted(scores.values())[math.ceil(0.975 * (len(scores) + 1)) - 1]


if __name__ == "__main__":
    import argparse
    from pathlib import Path

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pilot", type=Path)
    print(calibrate(parser.parse_args().pilot))
