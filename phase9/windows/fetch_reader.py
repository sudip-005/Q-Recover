"""Fetch the checked shared reader only when Windows has just the Studio folder."""

import hashlib
import io
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from zipfile import ZipFile

REV = "4ba4f90a3422aff3462ad3a2637b754b0b3ebcd9"
INVENTORY = "e176360fdff49e518939ffab23ab2eeb4b6641610a473ad55ac30b0abd8214ae"
URL = f"https://codeload.github.com/sudip-005/Q-Recover/zip/{REV}"
LIMIT = 16 * 1024 * 1024
CORE = Path(__file__).resolve().parents[1] / ".runtime-win"
FILES = {
    "recover.py",
    "phase6/viewer.html",
    "phase8/__init__.py",
    "phase8/tables.py",
    "results/phase8/TABLES.md",
    "results/phase6/frozen/model.json",
    "results/phase61/lock.json",
    *(f"results/phase41/models/prefix{s}.npz" for s in (42, 43, 44)),
}


def unpack(source, target):
    # Select only names from the pinned manifest. Never extract archive paths.
    with ZipFile(source) as z:

        def checked(name, digest):
            item = z.getinfo(f"Q-Recover-{REV}/{name}")
            if item.file_size > LIMIT:
                raise ValueError("Unexpected file size")
            data = z.read(item)
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError(f"Incorrect shared file {name}")
            return data

        manifest = checked("phase8/SHA256SUMS", INVENTORY)
        for line in manifest.decode("ascii").splitlines():
            digest, name = line.split("  ")
            if name in FILES or (
                name.endswith(".py")
                and name.split("/")[0]
                in {"baseline", "benchmark", "phase4", "phase5", "phase6"}
            ):
                data = checked(name, digest)
                path = target / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)


def main():
    if CORE.is_dir():
        return
    print("Downloading the Q-Recover reader and frozen models once...")
    with urlopen(URL, timeout=60) as response:
        payload = response.read(LIMIT + 1)
    if len(payload) > LIMIT:
        raise ValueError("Unexpected source archive size")
    with TemporaryDirectory(dir=CORE.parent) as tmp:
        staging = Path(tmp) / "reader"
        unpack(io.BytesIO(payload), staging)
        staging.rename(CORE)


if __name__ == "__main__":
    main()
