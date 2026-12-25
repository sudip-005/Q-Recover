"""Read only the whole-file policy frozen before test collection."""

import hashlib
import json
from pathlib import Path

from .model import accepted, estimate, matrix

FROZEN = Path(__file__).resolve().parents[1] / "results/phase6/frozen/model.json"
MODEL_SHA = "8e77db26dc01be657b4781b39809a2df8f61c8f790fcc8eed16fa6d1511c581f"


def load_model(path=FROZEN):
    blob = path.read_bytes()
    if hashlib.sha256(blob).hexdigest() != MODEL_SHA:
        raise ValueError("Changed Phase 6 estimator")
    model = json.loads(blob)
    estimate(model, matrix([]))
    accepted(0.0, model["threshold"])
    return model
