"""Check an extracted private evidence bundle and regenerate its public tables."""

import argparse
from pathlib import Path

from benchmark.pilot import digest, save

from .report import load, report


def inventory(root):
    # The inventory is a transport check, not proof of authenticity.
    return {
        str(p.relative_to(root)): digest(p.read_bytes())
        for p in sorted(root.rglob("*"))
        if p.is_file() and p != root / "inventory.json"
    }


def check(root, out):
    if inventory(root) != load(root / "inventory.json"):
        raise ValueError("Missing, changed or unexpected evidence")
    report(root, out)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument(
        "--create-inventory",
        action="store_true",
        help="Only for the original experimenter",
    )
    args = p.parse_args()
    if args.create_inventory:
        path = args.root / "inventory.json"
        if path.exists():
            raise FileExistsError(path)
        save(path, inventory(args.root))
    check(args.root, args.out)
