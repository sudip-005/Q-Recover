"""Build a trusted, pre-loss index. Only ranges matching the same file may survive."""

import argparse
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path

from baseline.carve import MAX_BYTES
from recover import validate_jpeg

STEP = 512
SCHEMA = "q-recover-sha256-512-v1"
MAX_INDEX = 64 * 1024**2


def sha(data):
    return hashlib.sha256(data).hexdigest()


def chunks(data):
    return [sha(data[i : i + STEP]) for i in range(0, len(data), STEP)]


def bounded(path, limit):
    if not path.is_file() or not 0 < path.stat().st_size <= limit:
        raise ValueError("Expected a non-empty regular file within size limits")
    with path.open("rb") as stream:
        blob = stream.read(limit + 1)
    if not 0 < len(blob) <= limit:
        raise ValueError("Input size changed")
    return blob


def make_index(paths):
    files = {}
    for path in paths:
        blob = bounded(path, MAX_BYTES)
        validate_jpeg(blob)
        files[sha(blob)] = [len(blob), chunks(blob)]
    if not files:
        raise ValueError("Empty index")
    blob = (
        json.dumps(
            {"schema": SCHEMA, "files": files}, sort_keys=True, separators=(",", ":")
        ).encode()
        + b"\n"
    )
    if len(blob) > MAX_INDEX:
        raise ValueError("Index exceeds 64 MiB")
    return blob


def unique(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("Repeated index field")
    return result


def valid(s):
    return type(s) is str and re.fullmatch("[a-f0-9]{64}", s)


class Catalog:
    def __init__(self, blob):
        if len(blob) > MAX_INDEX:
            raise ValueError("Oversize index")
        index = json.loads(blob, object_pairs_hook=unique)
        if (
            not isinstance(index, dict)
            or set(index) != {"schema", "files"}
            or index["schema"] != SCHEMA
            or not isinstance(index["files"], dict)
            or not index["files"]
        ):
            raise ValueError("Invalid block index")
        self.entries = index["files"]
        self.digest = sha(blob)
        self.by_size = defaultdict(list)
        self.by_first = defaultdict(list)
        for key, entry in self.entries.items():
            if not valid(key) or type(entry) is not list or len(entry) != 2:
                raise ValueError("Invalid file entry")
            length, blocks = entry
            if (
                type(length) is not int
                or not 0 < length <= MAX_BYTES
                or type(blocks) is not list
                or len(blocks) != (length + STEP - 1) // STEP
                or not all(map(valid, blocks))
            ):
                raise ValueError("Invalid block inventory")
            self.by_size[length].append(key)
            self.by_first[blocks[0]].append(key)

    def match(self, data, *, partial=False):
        """Return exact, verified prefix, unique localized damage, or no match."""
        values = chunks(data)
        key = sha(data)
        n = len(data)
        if key in self.entries:
            if self.entries[key] != [n, values]:
                raise ValueError("Index contradicts the whole-file digest")
            return "prefix" if partial else "exact", []
        if partial:
            if n and n % STEP == 0:
                for ref in self.by_first.get(values[0], ()):
                    length, parts = self.entries[ref]
                    if n < length and parts[: len(values)] == values:
                        return "prefix", []
            return "unmatched", []
        choices = []
        for ref in self.by_size.get(n, ()):
            other = self.entries[ref][1]
            bad = []
            different = set()
            for i, (a, b) in enumerate(zip(values, other, strict=True)):
                if a == b:
                    different.add(a)
                else:
                    bad.append(i)
                    if len(bad) > 2:
                        break
            if not bad:
                raise ValueError("Index contradicts the block digests")
            if (
                len(different) >= 2
                and len(bad) * 4 <= len(values)
                and len(bad) <= 2
                and bad[-1] - bad[0] < 2
            ):
                choices.append(bad)
        if len(choices) != 1:
            return "unmatched", []
        bad = choices[0]
        left = STEP * bad[0]
        right = min(n, STEP * (bad[-1] + 1))
        return "localized", [[left, right - left]]


def clip(extents, start, length):
    """Map an interval in a reconstructed candidate back to physical disk bytes."""
    cursor = 0
    spans = []
    for pos, n in extents:
        a = max(cursor, start)
        b = min(cursor + n, start + length)
        if a < b:
            spans.append([pos + a - cursor, b - a])
        cursor += n
    if length <= 0 or sum(n for _, n in spans) != length:
        raise ValueError("Unmapped file interval")
    return spans


def salvage(data, extents, header, gaps):
    # Never concatenate across an omitted interval or fill the gap.
    ((start, n),) = gaps
    if start < 0 or n <= 0 or start + n > len(data):
        raise ValueError("Invalid gap")
    parts = []
    for a, b in ((0, start), (start + n, len(data))):
        if a < b:
            parts.append(
                {
                    "name": f"partial/{header:012x}-{a:08x}.partial",
                    "file_offset": a,
                    "bytes": b - a,
                    "sha256": sha(data[a:b]),
                    "extents": clip(extents, a, b - a),
                }
            )
    return parts


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("originals", type=Path, nargs="+")
    args = p.parse_args()
    blob = make_index(args.originals)
    parsed = Catalog(blob)
    with args.out.open("xb") as f:
        f.write(blob)
    print(len(parsed.entries), "files", parsed.digest)
