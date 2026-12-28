"""Validate training-only provenance without making it visible to a ranker."""

from itertools import combinations
from pathlib import Path


def validate_index(rows):
    if not rows:
        raise ValueError("Empty split")
    names = set()
    graphs = {}
    for r in rows:
        name = r["name"]
        if not name or Path(name).name != name or name in (".", "..") or name in names:
            raise ValueError("Duplicate or invalid training item")
        names.add(name)
        key = (r["group"], r["labels"])
        if graphs.setdefault(r["graph"], key) != key:
            raise ValueError("Graph has conflicting labels or groups")


def unique_examples(examples, index):
    """Do not upweight indistinguishable graphs from different gap layouts."""
    validate_index(index)
    first = {}
    for example, r in zip(examples, index, strict=True):
        first.setdefault(r["graph"], example)
    return list(first.values())


def separate(train, validation):
    """Keep old archives readable, but never silently mix old/new provenance."""
    validate_index(train)
    validate_index(validation)
    for field in ("group", "name", "graph"):
        if {r[field] for r in train} & {r[field] for r in validation}:
            raise ValueError("Split overlap")
    rows = train + validation
    if not any("subjects" in r for r in rows):
        return
    by_group = {}
    for r in rows:
        members = r.get("subjects")
        if not members or by_group.setdefault(r["group"], members) != members:
            raise ValueError("Incomplete or conflicting photo provenance")
    for a, b in combinations(by_group.values(), 2):
        if any(
            x[0] == y[0] or x[1] == y[1] or (x[2] ^ y[2]).bit_count() <= 5
            for x in a
            for y in b
        ):
            raise ValueError("Photo overlap across groups")
