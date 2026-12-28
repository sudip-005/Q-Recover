"""Blind inference for small controlled NTFS fixtures. No answer keys."""

import argparse
import hashlib
import json
import math
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

from baseline import carve as jpeg

from .acceptance import withheld
from .graph import BLOCK, graph, read_volume
from .scoring import METHODS, score

SEEDS = (42, 43, 44)
WIDTH = 4
STOP = 0.98


def peak_kib():
    """Report peak resident memory in KiB on Linux and Windows."""
    import sys

    if sys.platform == "win32":
        import ctypes as c
        from ctypes import wintypes

        class Counters(c.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("page_faults", wintypes.DWORD),
                ("peak_working_set", c.c_size_t),
                ("other_counts", c.c_size_t * 7),
            ]

        counters = Counters()
        counters.cb = c.sizeof(counters)
        current = c.windll.kernel32.GetCurrentProcess
        current.restype = wintypes.HANDLE
        query = c.windll.psapi.GetProcessMemoryInfo
        query.argtypes = (wintypes.HANDLE, c.POINTER(Counters), wintypes.DWORD)
        if not query(current(), c.byref(counters), counters.cb):
            raise c.WinError()
        return counters.peak_working_set // 1024

    import resource

    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss


def predict(g, method, models):
    if method in ("layout", "content"):
        return score(g, method)
    result = []
    for seed in SEEDS if method != "boost" else [42]:
        with np.load(models / f"{method}{seed}.npz", allow_pickle=False) as w:
            result.append(score(g, method, dict(w)))
    return np.mean(result, axis=0)


def search(raw, g, values, folder, *, cache=None, confirmation=None):
    """Use identical constraints, prefix evidence and beam budget for every ranker."""
    if np.shape(values) != (g["edges"].shape[1],) or not np.isfinite(values).all():
        raise ValueError("Invalid link scores")
    spans = g["spans"].tolist()
    chunks = [raw[a : a + n] for a, n in spans]
    blocks = [set(range(a, a + n, BLOCK)) for a, n in spans]
    headers = defaultdict(list)
    for i, (a, n) in enumerate(spans):
        if chunks[i].startswith(jpeg.SOI):
            headers[a].append(i)
    probs = defaultdict(list)
    for k, (i, j) in enumerate(g["edges"].T.tolist()):
        probs[i].append((j, float(values[k])))
    for i, actions in probs.items():
        norm = float(np.logaddexp.reduce([v for _, v in actions]))
        probs[i] = [(j, v - norm) for j, v in actions]
    memo = {} if cache is None else cache.copy()
    initial_calls = len(memo)

    def inspect(path, data):
        if path not in memo:
            memo[path] = jpeg.continuity(data)
        return memo[path]

    claimed = set()

    def attempt(head):
        beam = []
        for i in headers[head]:
            if blocks[i] & claimed:
                continue
            state, seam = inspect((i,), chunks[i])
            if state > 0:
                return (i,), state
            if state == 0:
                beam.append((0.0, (i,), chunks[i], blocks[i], seam))
        for _ in range(jpeg.MAX_RUNS - 1):
            completed = {}
            pending = []
            for cost, path, data, occupied, initial in beam:
                i = path[-1]
                if any(j == i and p >= math.log(STOP) for j, p in probs[i]):
                    continue
                for j, p in probs[i]:
                    if j == i or blocks[j] & occupied or blocks[j] & claimed:
                        continue
                    if len(data) + len(chunks[j]) > jpeg.MAX_BYTES:
                        continue
                    candidate = path + (j,)
                    buf = data + chunks[j]
                    size, seam = inspect(candidate, buf)
                    if size < 0:
                        continue
                    value = cost + p
                    if size:
                        if size <= len(data):
                            continue
                        peak, second, third, interior = jpeg.edge_costs(buf[:size])
                        if (
                            second > jpeg.MAX_SECOND_EDGE
                            or third > jpeg.MAX_THIRD_EDGE
                            or interior > jpeg.MAX_INTERIOR_EDGE
                        ):
                            continue
                        quality = value - peak - second / 2 - third / 4
                        key = extent_key(path_extents(spans, candidate, size))
                        completed[key] = max(
                            (quality, candidate, size),
                            completed.get(key, (-math.inf, (), 0)),
                        )
                    else:
                        pending.append(
                            (
                                value - max(0, seam - initial) / 6,
                                candidate,
                                value,
                                initial,
                            )
                        )
            if completed:
                order = sorted(completed.values(), reverse=True)
                if len(order) > 1 and order[0][0] - order[1][0] < jpeg.MIN_MARGIN:
                    break
                return order[0][1:]
            if not pending:
                break
            beam = []
            for _, path, cost, start in sorted(pending, reverse=True)[:WIDTH]:
                beam.append(
                    (
                        cost,
                        path,
                        b"".join(chunks[k] for k in path),
                        set.union(*(blocks[k] for k in path)),
                        start,
                    )
                )
        return (), 0

    results = {}
    for _ in range(2):
        before = len(results)
        for head in headers:
            if head in results:
                continue
            path, size = attempt(head)
            if size:
                results[head] = path, size
                for i in path:
                    claimed.update(blocks[i])
        if len(results) == before:
            break
    records = export(
        results,
        headers,
        probs,
        blocks,
        chunks,
        inspect,
        claimed,
        spans,
        folder,
        confirmation=confirmation,
    )
    return records, len(memo) - initial_calls


def extent_key(extents):
    """The physical byte sequence, independent of adjacent run boundaries."""
    key = []
    for offset, n in extents:
        if n <= 0:
            raise ValueError("Empty extent")
        if key and sum(key[-1]) == offset:
            key[-1] = (key[-1][0], key[-1][1] + n)
        else:
            key.append((offset, n))
    return tuple(key)


def path_extents(spans, path, size):
    pieces = []
    for i in path:
        if size <= 0:
            break
        start, n = spans[i]
        count = min(size, n)
        pieces.append([start, count])
        size -= count
    if size:
        raise ValueError("Short export")
    return pieces


def export(
    results,
    headers,
    probs,
    blocks,
    chunks,
    inspect,
    claimed,
    spans,
    folder,
    *,
    confirmation=None,
    vetoes=None,
):
    """Shared Phase 4.2 acceptance checks and byte-for-byte export."""
    flags = dict(vetoes or {})
    if confirmation is not None:
        for h, (path, size) in results.items():
            key = extent_key(path_extents(spans, path, size))
            if confirmation.get(h) != key:
                flags.setdefault(h, {"reason": "unconfirmed_path"})
    flags = withheld(results, headers, probs, blocks, chunks, inspect, vetoes=flags)
    # Preserve the more informative pre-existing veto on disputed paths.
    # Only annotate an existing decision, never authorize a new export here.
    if any(v["reason"] == "unconfirmed_path" for v in flags.values()):
        original = withheld(results, headers, probs, blocks, chunks, inspect)
        for h in flags.keys() & original.keys():
            if flags[h]["reason"] == "unconfirmed_path":
                flags[h] = original[h]
    for head in flags:
        results.pop(head)
    # A vetoed provisional candidate may overlap a valid later placement.
    claimed.clear()
    for path, size in results.values():
        for offset, count in path_extents(spans, path, size):
            claimed.update(range(offset, offset + count, BLOCK))
    records = []
    for head in headers:
        diagnostic = flags.get(head, {})
        path, size = results.get(head, ((headers[head][0],), 0))
        if not size and (
            diagnostic.get("metadata_offset", BLOCK) < BLOCK
            or head in claimed
            or inspect((path[0],), chunks[path[0]])[0] < 0
        ):
            records.append(
                {"header": head, "status": "rejected", "extents": [], **diagnostic}
            )
            continue
        count = size or BLOCK
        extents = path_extents(spans, path, count)
        name = f"{head:012x}" + (".jpg" if size else ".partial")
        if folder is not None:
            with (folder / name).open("xb") as f:
                for i, (_, n) in zip(path, extents, strict=False):
                    f.write(chunks[i][:n])
        records.append(
            {
                "header": head,
                "status": "complete" if size else "partial",
                "name": name,
                "extents": extents,
                **diagnostic,
            }
        )
    return records


def recover(image, out, method, models):
    start = time.perf_counter()
    if method == "baseline":
        # The unchanged Phase 3.5 reader has its own dynamic candidate retries.
        probes = 0
        original = jpeg.continuity

        def counted(data):
            nonlocal probes
            probes += 1
            return original(data)

        jpeg.continuity = counted
        try:
            r = jpeg.carve(image, out)
        finally:
            jpeg.continuity = original
    else:
        out.mkdir(parents=True, exist_ok=False)
        raw = read_volume(image)
        g = graph(raw)
        values = predict(g, method, models)
        records, calls = search(raw, g, values, out)
        probes = int(g["calls"]) + calls
        r = {"outputs": records, "source_sha256": hashlib.sha256(raw).hexdigest()}
    r.update(
        method=method,
        seconds=time.perf_counter() - start,
        probes=probes,
        peak_kib=peak_kib(),
    )
    if method != "baseline":
        # Static candidates and unmasked scores allow independent ranking checks.
        np.savez_compressed(out / "actions.npz", **g, values=values)
    (out / "report.json").write_text(json.dumps(r) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("image", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--method", required=True, choices=(*METHODS, "baseline"))
    p.add_argument("--models", type=Path, default=Path("results/phase4/models"))
    a = p.parse_args()
    recover(a.image, a.out, a.method, a.models)
