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
from phase9.backend.engine import (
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

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "frontend"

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
    code = (WEB / "9.4-gnn-explorer/network.js").read_text()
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
            assert result("GET", "/phase9/backend/engine.py", {}) == 404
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


def test_study_data_is_separate():
    from phase9.build import benchmark

    table = benchmark()
    assert table["readers"][0] == ["Q-Recover", [721, 743], [721, 935], 54]
    assert len(table["solvers"]) == 5


def test_signed_copy_limits(original):
    from phase9.backend.compare import preloss, signed_check

    signed = preloss(original)
    assert signed_check(signed, original)["status"] == "verified_original"
    one, _ = damage(original, "flip", 1)
    proof = signed_check(signed, one)
    assert proof["status"] == "verified_repair" and proof["restored"] == sha(original)
    for damaged in (damage(original, "flip", 2)[0], original[:-1], bytes(1)):
        assert signed_check(signed, damaged)["status"] == "unverified"
    assert signed_check(preloss(sample(1)), original)["status"] == "unverified"


def test_comparison_rejects_invented_bytes(tmp_path):
    from phase9.backend.compare import assess

    (tmp_path / "test").write_bytes(b"yes")
    record = {"header": 0, "status": "complete", "name": "test", "extents": [[0, 3]]}
    with pytest.raises(ValueError):
        assess(tmp_path, [record], b"bad", 0, b"yes", 1)
    assert assess(tmp_path, [record], b"yes", 0, b"no", 2)["status"] == "different"


@ntfs
def test_optional_photorec(disk, original, monkeypatch):
    from phase9.backend import compare

    monkeypatch.setattr(compare.shutil, "which", lambda name: None)
    trace = disk.simulate(original, 5, "clean", 0)
    assert trace["race"][0]["status"] == "exact"
    assert trace["race"][1]["status"] == "partial"
    assert trace["race"][2] == {"status": "unavailable"}


@pytest.mark.skipif(
    not shutil.which("node") or not shutil.which("g++"),
    reason="Needs Node and C++ for the hardware protocol check",
)
def test_serial_protocol(tmp_path):
    js = (WEB / "9.8-led-wall/wall.js").read_text()
    # Use the exact JS encoder from the app on a virtual 4,096-cluster disk.
    output = subprocess.check_output(
        [
            "node",
            "-e",
            js[: js.index("async function disconnectPanel")]
            + """
const cells=new Uint8Array(4096);
cells[16]=4;cells[18]=5;cells[359]=6;
process.stdout.write(packet(frameCodes(cells,1)));
""",
        ]
    )
    runner = tmp_path / "panel.cpp"
    runner.write_text("""
#include "Panel.h"
#include <iostream>
#include <cassert>
int main(){
    Panel panel;
    char c;
    int n=0;
    while(std::cin.get(c))if(panel.feed(c))n++;
    assert(n==1);
    assert(panel.pixels[1]==5 && panel.pixels[22]==6 && panel.pixels[255]==8);
    assert(Panel::position(16)==31 && Panel::position(31)==16);
}
""")
    exe = tmp_path / "panel"
    subprocess.run(
        [
            "g++",
            "-std=c++11",
            "-Wall",
            "-Werror",
            "-I",
            str(ROOT / "hardware" / "StudioMatrix"),
            str(runner),
            "-o",
            str(exe),
        ],
        check=True,
    )
    assert len(output) == 264
    subprocess.run(
        [str(exe)],
        input=output + b"junk\n" + output[:4] + b"1" + output[5:] + b"x" * 513 + b"\n",
        check=True,
    )


@ntfs
@pytest.mark.skipif(not shutil.which("node"), reason="Needs Node with WebCrypto")
def test_browser_verifies_only_the_target(disk, original):
    js = (WEB / "9.6-integrity-lab/integrity.js").read_text()
    trace = disk.simulate(original, 4, "flip", 1)
    assert trace["race"][0]["status"] == "different"
    assert trace["race"][0]["hash"] == trace["rows"][0]["hash"]
    assert trace["race"][2]["status"] in ("none", "unavailable", "different")
    code = js[js.index("const unpack") : js.index("function downloadVerified")]
    subprocess.run(
        [
            "node",
            "-e",
            code
            + """
const crypto=require('node:crypto').webcrypto;
const assert=require('node:assert/strict');
const t=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
(async()=>{
  const src=outputBytes(t);
  assert.equal(await digest(src),t.rows[0].hash);
  const fixed=await verifySigned(src,t.proof,t.original);
  assert.equal(await digest(fixed),t.original);
  await assert.rejects(verifySigned(src,t.proof,t.payload));
  src[33]^=1;
  await assert.rejects(verifySigned(src,t.proof,t.original));
})().catch(e=>{console.error(e);process.exitCode=1});
""",
        ],
        input=json.dumps(trace),
        text=True,
        check=True,
        timeout=10,
    )


@ntfs
def test_custom_photo_loopback():
    """Exercise the real local worker with an input outside the portable set."""
    image = sample(0, variant=3)
    with site(0) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            c = HTTPConnection(server.authority, timeout=62)
            c.request(
                "POST",
                "/trial/custom-4-flip-1",
                image,
                {
                    "Origin": "http://" + server.authority,
                    "X-Studio-Key": server.key,
                },
            )
            response = c.getresponse()
            assert response.status == 200
            t = json.loads(response.read())
            c.close()
            assert t["original"] == sha(image)
            assert t["payload"] != t["original"]
            assert len(t["race"]) == 3
            assert t["race"][0]["status"] != "exact"
        finally:
            server.shutdown()
            thread.join(timeout=5)


def test_all_subphase_scripts_are_bundled_once():
    from phase9.build import BUNDLES

    paths = [name for group in BUNDLES.values() for name in group]
    expected = {
        p.relative_to(WEB).as_posix()
        for p in WEB.rglob("*")
        if p.suffix in {".js", ".css"}
    }
    assert len(paths) == len(set(paths))
    assert set(paths) == expected
    assert {name[:3] for name in paths if name.startswith("9.")} == {
        f"9.{n}" for n in range(1, 9)
    }


def test_portable_studio_matches_live_sources():
    import base64
    import gzip

    from phase9.backend.engine import LEVELS, NAMES
    from phase9.build import benchmark

    page = (ROOT / "Q_Recover_Studio.html").read_text(encoding="utf-8")
    data, _ = json.JSONDecoder().raw_decode(page.split("const DATA=", 1)[1])
    assert data["token"] is None
    assert data["benchmark"] == benchmark()
    assert render(data) == page
    trials = json.loads(gzip.decompress(base64.b64decode(data["packed"], validate=True)))
    assert set(trials) == {
        f"{sample_id}-{pieces}-{mode}-{level}"
        for sample_id in range(len(NAMES))
        for pieces in range(1, 9)
        for mode, levels in LEVELS.items()
        for level in levels
    }
