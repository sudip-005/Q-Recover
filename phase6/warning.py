"""Read the warning limit frozen from intact validation controls."""

import json
from pathlib import Path

from .catalog import sha

BASE = Path(__file__).resolve().parent
LOCK = BASE.parent / "results/phase61/lock.json"
LOCK_SHA = "59cb0d68b8acf2eaadf4f0b3db41fa0f4e51f6f5294ea21042908fe8b5bbe94b"


def warning_limit(path=LOCK):
    blob = path.read_bytes()
    if sha(blob) != LOCK_SHA:
        raise ValueError("Changed visual warning policy")
    policy = json.loads(blob)
    if sha((BASE / "screen.py").read_bytes()) != policy["screen"]:
        raise ValueError("Changed visual detector")
    return policy["cutoff"]
