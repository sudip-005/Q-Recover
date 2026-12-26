"""Score official CFReDS graphics images outside the NTFS study."""

import argparse
import bz2
import json
import traceback
from pathlib import Path
from tempfile import TemporaryDirectory

from benchmark.pilot import save
from benchmark.score import photorec, verify_copy

from .fixtures import RESULTS, verified
from .run import measure


def score(raw, folder, tool, refs):
    if tool == "whole":
        path = folder / "photorec/pr.1"
        rows = list(photorec(path))
    else:
        path = folder / "files"
        rows = json.loads((path / "report.json").read_bytes())["outputs"]
    hit = set()
    extra = 0
    for row in rows:
        if row["status"] == "rejected":
            continue
        data = (path / row["name"]).read_bytes()
        verify_copy(raw, row, data)
        match = next((key for key, ref in refs.items() if ref == data), None)
        if not match or match in hit:
            extra += 1
        else:
            hit.add(match)
    return {
        "targets": len(refs),
        "exact": len(hit),
        "extra": extra,
        "matches": sorted(hit),
        "outputs": rows,
    }


def evaluate(root, out):
    sources = json.loads((RESULTS / "nist_sources.json").read_bytes())
    out.mkdir(mode=0o700, exist_ok=False, parents=True)
    for level in range(6):
        name = f"L{level}_Graphic.dd.bz2"
        raw = bz2.decompress(verified(root / name, sources[name]))
        with TemporaryDirectory(dir=out) as workspace:
            image = Path(workspace) / "raw.dd"
            image.write_bytes(raw)
            for tool in ("raw", "whole"):
                folder = out / f"L{level}-{tool}"
                timing = measure(image, root, folder, tool)
                record = {"level": level, "tool": tool, **timing}
                if "failure" not in timing:
                    try:
                        refs = {
                            k: verified(root / k, sources[k])
                            for k in ("09260002.jpg", "02010026.jpg")
                            if k == "09260002.jpg" or level == 4
                        }
                        record.update(score(raw, folder, tool, refs))
                    except (OSError, ValueError, KeyError, IndexError):
                        record["failure"] = traceback.format_exc()
                save(out / (folder.name + ".json"), record)
                print({k: v for k, v in record.items() if k != "outputs"}, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    evaluate(**vars(p.parse_args()))
