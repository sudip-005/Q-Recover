"""Load the checked x86-64 build of baseline/decoder.c on Windows."""

import ctypes
import hashlib
from pathlib import Path

DECODER = Path(__file__).with_name("decoder.dll")
SHA256 = "e2ae5875cfc769ddc7d7fd13c14ffe370f0d9065c1e132eba39df9e751feb5b8"


def load_decoder():
    if hashlib.sha256(DECODER.read_bytes()).hexdigest() != SHA256:
        raise RuntimeError("Windows decoder changed. Extract a fresh Q-Recover ZIP.")
    return ctypes.CDLL(str(DECODER))
