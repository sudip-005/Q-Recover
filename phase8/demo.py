"""Build a self-contained side-by-side demonstration from two real reader runs."""

import argparse
import base64
import json
from pathlib import Path

from benchmark.score import verify_copy
from phase6.catalog import sha
from phase6.demo import demo as fixture

NAME = "Q_Recover_Phase8_Demo.html"


def demo(out):
    checked = fixture(out)
    review = json.loads((out / "review/report.json").read_bytes())
    raw = (out / "example.img").read_bytes()
    if sha(raw) != checked["source_sha256"] or sha(raw) != review["source_sha256"]:
        raise ValueError("Different inputs")
    proofs = set((out / "trusted.txt").read_text().splitlines())
    after = {row["header"]: row for row in checked["outputs"]}
    examples = []
    for row in sorted(review["outputs"], key=lambda r: r["header"]):
        decision = after[row["header"]]
        data = (out / "review" / row["name"]).read_bytes()
        verify_copy(raw, row, data)
        if sha(data) != row["sha256"] or row["sha256"] != decision.get(
            "sha256", decision.get("candidate_sha256")
        ):
            raise ValueError("Unpaired candidate")
        if (row["sha256"] in proofs) != (decision["status"] == "complete"):
            raise ValueError("Incorrect verification")
        preview = None
        if row["status"] == "review":
            preview = "data:image/jpeg;base64," + base64.b64encode(data).decode("ascii")
        examples.append(
            {
                "header": row["header"],
                "sha256": row["sha256"],
                "preview": preview,
                "extents": row["extents"],
                "before": row["status"],
                "after": decision["status"],
                "warning": bool(row.get("warning")),
            }
        )
    if [(e["before"], e["after"]) for e in examples] != [
        ("review", "complete"),
        ("review", "rejected"),
        ("partial", "partial"),
    ]:
        raise ValueError("Unexpected demonstration")
    payload = json.dumps(
        {"source": sha(raw), "cases": examples}, allow_nan=False
    ).replace("<", "\\u003c")
    template = Path(__file__).with_name("demo.html").read_text()
    page = out / NAME
    with page.open("x", encoding="utf-8") as f:
        f.write(template.replace("/*DATA*/", payload))
    return page


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    print(demo(p.parse_args().out).resolve())
