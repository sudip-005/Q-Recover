"""Blind feature extraction. Only the outer process can see the labels."""

import json
from pathlib import Path

from phase5.reader import recover

from .features import measurements


def observe(image, folder, models):
    recover(image, folder, models, [("calls", "beam", 42)])
    path = folder / "report.json"
    report = json.loads(path.read_text())
    features = measurements(folder, report)
    for r in report["outputs"]:
        if r["status"] == "complete":
            r["evidence"] = features[r["header"]]
    path.write_text(json.dumps(report, allow_nan=False) + "\n")
    return report


if __name__ == "__main__":
    observe(Path("/volume.img"), Path("/out/files"), Path("/models"))
