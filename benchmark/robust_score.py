"""Score blind Phase 3.5 exports against private, per-target ground truth."""

import argparse
import json
from collections import Counter
from itertools import pairwise
from pathlib import Path

from .photos import digest
from .score import validate_exports, verify_copy
from .volume import BLOCK, allocated, bitmap


def summary(c):
    fields = (
        "images",
        "targets",
        "intact",
        "damaged",
        "lost_header",
        "fragmented",
        "exact",
        "wrong",
        "wrong_on_damaged",
        "partial",
        "impure_partial",
        "no_export",
    )
    result = {name: c[name] for name in fields}
    claims = c["exact"] + c["wrong"]
    result["false_complete_rate"] = round(c["wrong"] / claims, 6) if claims else None
    return result


def evaluate(root, out, split):
    seal = json.loads((root / "seal.json").read_text())
    keys = root / "private"
    totals = {"all": Counter()}
    seen = set()
    for name, signature in seal.items():
        if not name.startswith(split + "-"):
            continue
        blob = (keys / name).read_bytes()
        if digest(blob) != signature:
            raise ValueError("Manifest changed")
        group = json.loads(blob)
        refs = []
        for meta in group["photos"]:
            data = (keys / (meta["sha256"] + ".jpg")).read_bytes()
            if digest(data) != meta["sha256"]:
                raise ValueError("Original changed")
            refs.append(data)
        for entry in group["images"]:
            image = root / "inputs" / split / entry["name"]
            if image.stem in seen or entry["name"] != image.name:
                raise ValueError("Invalid or repeated image")
            seen.add(image.stem)
            directory = out / image.stem / "qrecover"
            raw = image.read_bytes()
            report = json.loads((directory / "report.json").read_text())
            if not digest(raw) == report["source_sha256"] == entry["image_sha256"]:
                raise ValueError("Source mismatch")
            targets = {
                t["clusters"][0] * BLOCK: (t, r)
                for t, r in zip(entry["targets"], refs, strict=True)
            }
            if len(targets) != len(refs):
                raise ValueError("Repeated target header")
            validate_exports(report["outputs"], directory)
            bits = bitmap(image)
            used = set()
            c = Counter(images=1, targets=len(targets))
            for t, _ in targets.values():
                c["damaged" if t["damaged"] else "intact"] += 1
                c["lost_header"] += 0 in t["damaged"]
                c["fragmented"] += any(b != a + 1 for a, b in pairwise(t["clusters"]))
            names = set()
            exported = set()
            for record in report["outputs"]:
                if record["status"] == "rejected":
                    continue
                filename = record["name"]
                if Path(filename).name != filename or filename in names:
                    raise ValueError("Invalid filename")
                names.add(filename)
                data = (directory / filename).read_bytes()
                verify_copy(raw, record, data)
                for offset, n in record["extents"]:
                    for cluster in range(
                        offset // BLOCK, (offset + n - 1) // BLOCK + 1
                    ):
                        if cluster in used or allocated(bits, cluster):
                            raise ValueError("Allocated or reused cluster")
                        used.add(cluster)
                position = record["header"]
                target, reference = targets.get(position, (None, None))
                if position in exported:
                    raise ValueError("Duplicate output header")
                exported.add(position)
                if record["status"] == "partial":
                    c["partial"] += 1
                    c["impure_partial"] += (
                        reference is None or not reference.startswith(data)
                    )
                elif target and not target["damaged"] and data == reference:
                    c["exact"] += 1
                else:
                    c["wrong"] += 1
                    c["wrong_on_damaged"] += bool(target and target["damaged"])
            if names != {p.name for p in directory.iterdir()} - {"report.json"}:
                raise ValueError("Unreported output")
            c["no_export"] = len(targets.keys() - exported)
            totals.setdefault(entry["case"], Counter()).update(c)
            totals["all"].update(c)
    if not seen or seen != {p.name for p in out.iterdir() if p.is_dir()}:
        raise ValueError("Incomplete evaluation")
    return {case: summary(c) for case, c in totals.items()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("split", choices=["pets", "imagenette", "caltech"])
    args = parser.parse_args()
    print(json.dumps(evaluate(args.root, args.output, args.split), indent=2))
