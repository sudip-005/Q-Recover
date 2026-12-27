"""Studio integration checks against the unmodified reader and public checkpoints."""

import json
import math
import shutil
import subprocess
import threading
from http.client import HTTPConnection
from pathlib import Path

import pytest

from phase9.build import encode, render
from phase9.engine import (
    BLOCK,
    MAX_UPLOAD,
    N,
    Volume,
    damage,
    sample,
    sha,
    validate,
    weights,
)
from phase9.serve import site

ntfs = pytest.mark.skipif(not shutil.which("mkntfs"), reason="Needs mkntfs")


@pytest.fixture(scope="module")
def original():
    return sample(0)


@pytest.fixture(scope="module")
def disk(tmp_path_factory):
    return Volume(tmp_path_factory.mktemp("studio"))


@pytest.mark.parametrize("count", [1, 2, 4, 8, 32, 100])
def test_simulated_flips(original, count):
    out, faults = damage(original, "flip", count)
    assert out[:BLOCK] == original[:BLOCK] and out[-2:] == original[-2:]
    changes = [
        (i, a ^ b) for i, (a, b) in enumerate(zip(original, out, strict=True)) if a != b
    ]
    assert len(changes) == count
    assert all(bit.bit_count() == 1 for _, bit in changes)
    assert faults == sorted({i // BLOCK for i, _ in changes})
    assert damage(original, "flip", count) == (out, faults)


@pytest.mark.parametrize("percent", [5, 10, 25, 50, 75, 100])
def test_simulated_overwrite(original, percent):
    out, faults = damage(original, "overwrite", percent)
    n = math.ceil(len(original) / BLOCK)
    first = n - math.ceil(n * percent / 100)
    assert faults == list(range(first, n))
    assert len(out) == len(original)
    assert out[: first * BLOCK] == original[: first * BLOCK]
    assert out[first * BLOCK :] != original[first * BLOCK :]


@pytest.mark.parametrize(
    "mode,value",
    [("clean", 1), ("flip", True), ("flip", 3), ("overwrite", 101), ("other", 0)],
)
def test_invalid_damage(original, mode, value):
    with pytest.raises(ValueError):
        damage(original, mode, value)


def test_invalid_upload(original):
    validate(original)
    for data in (original[:32767], bytes(MAX_UPLOAD + 1), bytes(32768), original[:-1]):
        with pytest.raises((ValueError, OSError)):
            validate(data)


@ntfs
def test_nonoverlapping_layout(disk):
    for length in [8 * BLOCK, MAX_UPLOAD - 1, MAX_UPLOAD]:
        for count in range(1, 9):
            spans = disk.layout(length, count)
            assert len(spans) == count
            assert sum(n for _, n in spans) == math.ceil(length / BLOCK)
            taken = set()
            for start, n in spans:
                blocks = set(range(start, start + n))
                assert n > 0 and start > 0 and start + n <= N
                assert not taken.intersection(blocks)
                assert all(disk.state[k] in (0, 2) for k in blocks)
                taken.update(range(start - 1, start + n + 1))
    for count in [0, 9, False]:
        with pytest.raises(ValueError):
            disk.layout(MAX_UPLOAD, count)


@ntfs
@pytest.mark.parametrize(
    "mode,level", [("clean", 0), ("flip", 1), ("overwrite", 5), ("overwrite", 100)]
)
def test_blind_replay(disk, original, mode, level):
    before = sha(disk.base)
    trace = disk.simulate(original, 4, mode, level)
    assert sha(disk.base) == before
    assert trace["original"] == sha(original)
    assert (trace["payload"] == sha(original)) == (mode == "clean")
    assert trace["thumbnail"].startswith("data:image/jpeg;base64,")
    assert all(r["state"] != "complete" for r in trace["rows"])
    if level == 100:
        assert not trace["rows"]
        return
    (row,) = trace["rows"]
    assert row["cluster"] == trace["runs"][0][0]
    assert sum(n for _, n in row["extents"]) == row["size"]
    if mode == "clean":
        assert row["state"] == "review" and row["exact"] and not row["different"]
        assert row["hash"] == trace["original"]
    elif mode == "flip":
        assert row["state"] == "review" and not row["exact"] and row["different"] == 1
        assert row["preview"] and row["hash"] == trace["payload"]
    else:
        assert row["state"] == "partial" and not row["exact"] and not row["preview"]


@ntfs
@pytest.mark.skipif(not shutil.which("node"), reason="Needs Node for browser parity")
def test_browser_scores_and_fail_closed(disk, original):
    graph = disk.simulate(original, 4, "clean", 0)["graph"]
    code = Path(__file__).with_name("phase9").joinpath("network.js").read_text()
    check = """
const assert = require('node:assert/strict');
const {g,nets} = JSON.parse(require('node:fs').readFileSync(0,'utf8'));
const rows=predict(g,nets);
assert.equal(rows.flat().length,g.arcs.length);
for(const row of rows){
  assert(Math.abs(row.reduce((s,e)=>s+e.score,0)-1)<1e-8);
  for(const e of row)assert(Math.abs(g.expected[e.index]-e.logit)<1e-4);
}
g.expected[0]+=0.5;
assert.throws(()=>predict(g,nets),/scores differ/);
"""
    subprocess.run(
        ["node", "-e", code + check],
        check=True,
        text=True,
        input=json.dumps({"g": graph, "nets": weights()}),
        timeout=15,
    )


def test_inline_encoding():
    assert "</script" not in encode({"value": "</script>"})
    body = render({"token": "example"})
    assert "/*DATA*/" not in body and "FONTDATA" not in body
    assert "function predict(" in body and "class Disk" in body


@ntfs
def test_loopback_requests():
    with site(0) as server:
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()

        def result(method, path, headers):
            c = HTTPConnection(server.authority, timeout=8)
            try:
                c.request(method, path, headers=headers)
                r = c.getresponse()
                r.read()
                return r.status
            finally:
                c.close()

        try:
            assert result("GET", "/", {}) == 200
            assert result("GET", "/phase9/engine.py", {}) == 404
            assert result("GET", "/", {"Host": "wrong.example"}) == 404
            good = {"Origin": "http://" + server.authority, "X-Studio-Key": server.key}
            assert result("POST", "/trial/0-4-clean-0", {}) == 403
            assert (
                result("POST", "/trial/0-4-clean-0", dict(good, Origin="null")) == 403
            )
            for bad in [
                "custom-2-clean-0",
                "0-0-clean-0",
                "0-9-clean-0",
                "0-1-flip-3",
                "3-4-clean-0",
            ]:
                assert result("POST", "/trial/" + bad, good) == 400
        finally:
            server.shutdown()
            t.join(timeout=5)
