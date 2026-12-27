"""Advisory image-only JPEG tests. A quiet result does not prove integrity."""

import io

import numpy as np
from PIL import Image
from PIL.JpegImagePlugin import get_sampling

N = np.arange(8)
DCT = (0.5 * np.cos(np.pi / 8 * np.outer(N + 0.5, N))).astype(np.float32)
DCT[:, 0] /= np.sqrt(2)
SIGN = ((-1.0) ** N).astype(np.float32)
EDGE = DCT[0] - 0.5 * (DCT[1] - DCT[0])


def borders(b):
    center = b[1:-1, 1:-1]
    before = b[:-2, 1:-1]
    after = b[2:, 1:-1]
    top = (
        center[:, :, 0, :]
        - before[:, :, -1, :]
        - 0.5
        * (
            center[:, :, 1, :]
            - center[:, :, 0, :]
            + before[:, :, -1, :]
            - before[:, :, -2, :]
        )
    )
    bottom = (
        center[:, :, -1, :]
        - after[:, :, 0, :]
        - 0.5
        * (
            center[:, :, -2, :]
            - center[:, :, -1, :]
            + after[:, :, 0, :]
            - after[:, :, 1, :]
        )
    )
    return top @ DCT, bottom @ DCT


def block_scores(b):
    """Project border mismatch onto each AC basis. No pixel is changed."""
    t, z = borders(b)
    left, right = borders(b.transpose(0, 1, 3, 2))
    # The two opposed edges differ by a parity sign for each cosine.
    p, q = EDGE[:, None], EDGE[None, :]
    vertical = t[..., None, :] + z[..., None, :] * SIGN[:, None]
    horizontal = left[..., :, None] + right[..., :, None] * SIGN[None, :]
    corr = vertical * p + horizontal * q
    norm = 2 * (p * p + q * q)
    energy = (t * t + z * z)[..., None, :] + (left * left + right * right)[..., :, None]
    residual = np.maximum(0, energy - corr * (corr / norm))
    coef = DCT.T @ b[1:-1, 1:-1] @ DCT
    # Reduction in squared boundary cost if this one mode were absent.
    gain = np.maximum(0, 2 * corr * coef - norm * coef * coef)
    val = np.sqrt(gain) / (6 + np.sqrt(residual))
    val[:, :, 0, 0] = 0
    return val.max((2, 3))


def ac_score(plane):
    h, w = plane.shape[0] // 8, plane.shape[1] // 8
    blocks = plane[: h * 8, : w * 8].reshape(h, 8, w, 8).transpose(0, 2, 1, 3)
    # Include the adjacent blocks on either side of each strip.
    cost = np.concatenate(
        [block_scores(blocks[i : i + 18]) for i in range(0, h - 2, 16)]
    )
    i, j = np.unravel_index(cost.argmax(), cost.shape)
    return {
        "score": float(cost[i, j] / (0.5 + np.quantile(cost, 0.995))),
        "check": "block",
        "channel": "Y",
        "x": int(j + 1) * 8,
        "y": int(i + 1) * 8,
    }


def scan_score(array, sampling):
    """A small coherent offset can persist over a wrapped row of MCUs."""
    sy = 16 if sampling == 2 else 8
    sx = 16 if sampling in (1, 2) else 8
    idx = np.arange(sy, array.shape[0] - 3, sy)
    width = array.shape[1] // sx
    results = []
    for i in range(array.shape[2]):
        a = array[:, :, i]
        d = 2 if i and sampling == 2 else 1
        gap = a[idx + d - 1] - a[idx - d]
        grad = (a[idx + 2 * d - 1] - a[idx + d - 1] + a[idx - d] - a[idx - 2 * d]) * (
            0.5 if d == 1 else 0.75
        )
        cost = np.clip((gap - grad) / (1 + np.abs(grad)), -3, 3)
        cum = np.cumsum(
            np.r_[0.0, cost[:, : width * sx].reshape(-1, sx).mean(axis=1)],
            dtype="float64",
        )
        v = np.abs(cum[width:] - cum[:-width]) / width
        j = int(v.argmax())
        results.append(
            {
                "score": float(v[j]),
                "check": "step",
                "channel": ("Y", "Cb", "Cr")[i],
                "x": (j % width) * sx,
                "y": (1 + j // width) * sy,
            }
        )
    return max(results, key=lambda r: r["score"])


def features(data, visual):
    with Image.open(io.BytesIO(data), formats=["JPEG"]) as image:
        sampling = get_sampling(image)
        if (
            min(image.size) < 48
            or image.width * image.height > 4_000_000
            or image.mode not in ("L", "RGB")
            or visual["score"] is None
        ):
            return None
        image.draft("YCbCr", image.size)
        if image.mode not in ("L", "YCbCr"):
            return None
        x = np.asarray(image, dtype=np.float32)
    if x.ndim == 2:
        x = x[:, :, None]
    return [ac_score(x[:, :, 0]), scan_score(x, sampling), visual]


def strongest(checks, scales):
    strengths = [c["score"] / s for c, s in zip(checks, scales, strict=True)]
    j = int(np.argmax(strengths))
    return dict(checks[j], strength=strengths[j])


# Frozen on development and calibration only. Reproduce with phase7.calibrate73.
SCALES = (2.8408493995666504, 2.0033523457184916, 1.7290068864822388)
CUTOFF = 1.0109882396953493


def examine(data, visual):
    values = features(data, visual)
    if not values:
        return {"supported": False, "alert": False}
    peak = strongest(values, SCALES)
    return {
        "supported": True,
        "alert": peak["strength"] > CUTOFF,
        "peak": peak,
        "cutoff": CUTOFF,
    }


def annotate(rows, folder):
    for row in rows:
        if row["status"] != "review":
            continue
        check = examine((folder / row["name"]).read_bytes(), row["visual_check"])
        check["prior_warning"] = bool(row.get("warning"))
        row["forensics"] = check
        if check["alert"] and not check["prior_warning"]:
            row.update(
                warning=True, reason="frequency_anomaly", prior_reason=row["reason"]
            )


def standalone(data):
    """Screen exactly one anonymous JPEG, with no disk or reference evidence."""
    from baseline.carve import continuity

    from .screen import screen
    from .shift import CUTOFF as shift_limit
    from .shift import shift
    from .warning import warning_limit

    if not data or continuity(data)[0] != len(data):
        return {"decodes": False}
    visual = screen(data)
    dc = shift(data)
    previous = bool(
        (visual["score"] is not None and visual["score"] > warning_limit())
        or (dc and dc["score"] > shift_limit)
    )
    check = examine(data, visual)
    return {
        "decodes": True,
        "old": previous,
        "alert": previous or check["alert"],
        "detail": check,
    }


def batch(stream):
    """Read a length-prefixed stream. No filenames, labels or paired inputs."""
    from baseline.carve import MAX_BYTES

    while size := stream.read(4):
        n = int.from_bytes(size, "big")
        if len(size) != 4 or not 0 < n <= MAX_BYTES:
            raise ValueError("Invalid frame")
        data = stream.read(n)
        if len(data) != n:
            raise ValueError("Truncated frame")
        yield standalone(data)


if __name__ == "__main__":
    import argparse
    import json
    from pathlib import Path

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stream", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    with a.stream.open("rb") as stream:
        results = list(batch(stream))
    a.out.mkdir(exist_ok=False)
    (a.out / "observations.json").write_text(json.dumps(results, allow_nan=False))
