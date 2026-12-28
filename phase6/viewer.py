"""Generate an offline HTML report. Only checked byte ranges can become downloads."""

import base64
import io
import json
from pathlib import Path

from PIL import Image


def uri(data, mime):
    return f"data:{mime};base64," + base64.b64encode(data).decode("ascii")


def render(report, folder, *, standalone_demo=None):
    rows = []
    for r in report["outputs"]:
        row = r.copy()
        if "name" in r:
            path = folder / r["name"]
            if r["status"] in ("complete", "review"):
                with Image.open(path, formats=["JPEG"]) as image:
                    image.thumbnail((760, 480))
                    stream = io.BytesIO()
                    image.convert("RGB").save(stream, format="JPEG", quality=88)
                    row["preview"] = uri(stream.getvalue(), "image/jpeg")
            if standalone_demo:
                row["download"] = uri(path.read_bytes(), "application/octet-stream")
        if standalone_demo and "parts" in r:
            row["parts"] = [
                dict(
                    part,
                    download=uri(
                        (folder / part["name"]).read_bytes(), "application/octet-stream"
                    ),
                )
                for part in r["parts"]
            ]
        rows.append(row)
    info = dict(report, outputs=rows, demo=bool(standalone_demo))
    if standalone_demo:
        info["json"] = uri(json.dumps(report, indent=2).encode(), "application/json")
    encoded = json.dumps(info, allow_nan=False).replace("<", "\\u003c")
    template = Path(__file__).with_name("viewer.html").read_text(encoding="utf-8")
    out = standalone_demo or folder / "index.html"
    with out.open("x", encoding="utf-8") as f:
        f.write(template.replace("/*REPORT*/", encoded))
