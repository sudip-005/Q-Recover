"""Verify an explicit release inventory and optionally build an offline source ZIP."""

import argparse
import hashlib
import io
import re
import stat
from pathlib import Path, PurePosixPath
from zipfile import ZIP_STORED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = "phase8/SHA256SUMS"
PREFIX = "Q-Recover-phase-8/"
REQUIRED = {
    "recover.py",
    "Makefile",
    "baseline/decoder.c",
    "benchmark/volume.py",
    "phase6/viewer.html",
    "phase6/reader.py",
    "phase8/tables.py",
    "phase8/demo.html",
    "phase8/demo.py",
    "phase8/replay.py",
    "phase8/release.py",
    "phase8/requirements.txt",
    "phase7/study73.py",
    "phase7/photos73.py",
    "results/phase8/groups.csv",
    "results/phase8/TABLES.md",
    "results/phase6/frozen/model.json",
    "PHASE8.md",
    "MANUSCRIPT.md",
    *(f"results/phase41/models/prefix{i}.npz" for i in (42, 43, 44)),
}


def acceptable(name):
    parts = PurePosixPath(name).parts
    if name in (".gitignore", "Makefile"):
        return True
    if not re.fullmatch(
        r"[A-Za-z0-9_][A-Za-z0-9_.-]*(/[A-Za-z0-9_][A-Za-z0-9_.-]*)*", name
    ):
        return False
    if set(parts) & {"inputs", "private", "artifacts", "keys", "data", "__pycache__"}:
        return False
    if name.endswith(".npz"):
        return bool(
            re.fullmatch(
                r"results/phase4(1)?/models/(gnn|boost|mlp|prefix|local)4[234]\.npz",
                name,
            )
        )
    return name.endswith((".py", ".md", ".txt", ".html", ".c", ".json", ".csv"))


def checked_bytes(root, name):
    path = root / name
    if path.resolve() != path or not path.is_file():
        raise ValueError(f"Missing or linked file {name}")
    return path.read_bytes()


def collect(root=ROOT):
    root = root.resolve()
    manifest = checked_bytes(root, MANIFEST)
    items = {MANIFEST: manifest}
    for line in manifest.decode("ascii").splitlines():
        expected, sep, name = line.partition("  ")
        if not sep or not acceptable(name) or name in items:
            raise ValueError(f"Unexpected path {name}")
        data = checked_bytes(root, name)
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f"Content mismatch in {name}")
        items[name] = data
    missing = REQUIRED - set(items)
    if missing:
        raise ValueError(f"Missing release files {sorted(missing)}")
    return items


def pack(items):
    stream = io.BytesIO()
    with ZipFile(stream, "w", compression=ZIP_STORED) as z:
        for name, data in sorted(items.items()):
            entry = ZipInfo(PREFIX + name, date_time=(2026, 12, 28, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = (stat.S_IFREG | 0o644) << 16
            z.writestr(entry, data)
    return stream.getvalue()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, help="Create a new ZIP using the verified files")
    out = p.parse_args().out
    items = collect()
    print("Verified", len(items) - 1, "listed files")
    if out:
        blob = pack(items)
        with out.open("xb") as f:
            f.write(blob)
        print(hashlib.sha256(blob).hexdigest(), out)


if __name__ == "__main__":
    main()
