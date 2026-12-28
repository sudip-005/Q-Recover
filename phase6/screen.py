"""Blind JPEG anomaly evidence. This screen can warn, never certify a file."""

import io

import numpy as np
from PIL import Image
from PIL.JpegImagePlugin import get_sampling


def edges(blocks, chroma):
    # Cross-boundary residual after subtracting the local slope. The noise
    # floor avoids singular ratios on smooth regions and low-quality JPEGs.
    left, right = blocks[:-1], blocks[1:]
    jump = right[:, :, 0] - left[:, :, -1]
    slope = (right[:, :, 1] - right[:, :, 0] + left[:, :, -1] - left[:, :, -2]) / 2
    texture = np.abs(np.diff(blocks, axis=2)).mean(axis=2)
    scale = 2 + (texture[1:] + texture[:-1]) / 2
    if chroma:
        line = np.abs(np.median(jump / scale, axis=(1, 2)))
        cost = (np.abs(jump - slope) / scale).mean(axis=2)
    else:
        line = None
        cost = np.sqrt(np.mean((jump - slope) ** 2, axis=2)) / scale.mean(axis=2)
    return cost, line


def plane_scores(plane, sy, sx, chroma):
    rows, cols = plane.shape[0] // (8 * sy), plane.shape[1] // (8 * sx)
    if min(rows, cols) < 5:
        return []
    plane = plane[: rows * 8 * sy, : cols * 8 * sx]
    samples = plane.reshape(rows * 8, sy, cols * 8, sx).mean(
        axis=(1, 3), dtype=np.float32
    )
    blocks = samples.reshape(rows, 8, cols, 8).transpose(0, 2, 1, 3)
    v, lines = edges(blocks, chroma)
    h, _ = edges(blocks.transpose(1, 0, 3, 2), chroma)
    sides = np.stack([v[:-1, 1:-1], v[1:, 1:-1], h.T[1:-1, :-1], h.T[1:-1, 1:]], axis=2)
    # A natural scene edge can be strong on one side of a block.
    # Require multiple sides and normalize against this image's own tail.
    cost = (sides.sum(2) - sides.max(2)) / 3 if chroma else sides.min(2)
    i, j = np.unravel_index(cost.argmax(), cost.shape)
    score = cost[i, j] / (0.25 + float(np.quantile(cost, 0.995)))
    result = [(float(score), "block", int(j + 1) * 8 * sx, int(i + 1) * 8 * sy)]
    if chroma:
        result.append((float(lines.max()), "row", 0, int(lines.argmax() + 1) * 8 * sy))
    return result


def screen(data):
    with Image.open(io.BytesIO(data), formats=["JPEG"]) as photo:
        sampling = get_sampling(photo)
        if photo.mode not in {"L", "RGB"} or photo.width * photo.height > 4_000_000:
            return {"score": None, "check": "unsupported"}
        photo.draft("YCbCr", photo.size)
        if photo.mode not in {"L", "YCbCr"}:
            return {"score": None, "check": "unsupported"}
        img = np.asarray(photo)
        if img.ndim == 2:
            img = img[:, :, None]
        matches = []
        for idx in range(img.shape[2]):
            sy = 2 if idx and sampling == 2 else 1
            sx = 2 if idx and sampling in (1, 2) else 1
            for score, kind, x, y in plane_scores(img[:, :, idx], sy, sx, idx != 0):
                matches.append((score, kind, x, y, ("Y", "Cb", "Cr")[idx]))
    if not matches:
        return {"score": None, "check": "too_small"}
    value, kind, x, y, plane = max(matches)
    return {"score": value, "check": kind, "x": x, "y": y, "channel": plane}


if __name__ == "__main__":
    import json
    from pathlib import Path

    from .observe import observe

    folder = Path("/out/files")
    report = observe(Path("/volume.img"), folder, Path("/models"))
    for row in report["outputs"]:
        if row["status"] == "complete":
            row["screen"] = screen((folder / row["name"]).read_bytes())
    (folder / "report.json").write_text(json.dumps(report, allow_nan=False) + "\n")
