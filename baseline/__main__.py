import argparse
from pathlib import Path

from .carve import carve

parser = argparse.ArgumentParser(description="Carve a controlled NTFS volume read-only")
parser.add_argument("image", type=Path)
parser.add_argument("output", type=Path)
args = parser.parse_args()
carve(args.image, args.output)
