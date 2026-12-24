import argparse
import json
from pathlib import Path

from .pilot import build, replay

parser = argparse.ArgumentParser(description="Q-Recover Phase 2 benchmark")
commands = parser.add_subparsers(dest="action", required=True)
create = commands.add_parser("build")
create.add_argument("archive", type=Path)
create.add_argument("root", type=Path)
create.add_argument("--seed", type=int, default=42)
check = commands.add_parser("replay")
check.add_argument("root", type=Path)
args = parser.parse_args()
if args.action == "build":
    build(args.root, args.archive, args.seed)
else:
    print(json.dumps(replay(args.root), indent=2))
