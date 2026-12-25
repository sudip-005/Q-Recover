"""Final checks before a tentative JPEG is allowed to claim disk extents."""

import itertools
import math
from collections import deque
from xml.parsers import expat

from baseline.carve import MIN_MARGIN, header_segments

# Require the competing link to beat the combined mass of all other
# actions (including stop) by the same log margin used for final paths.
MIN_CLAIM_LOGP = -math.log1p(math.exp(-MIN_MARGIN))

XMP = b"http://ns.adobe.com/xap/1.0/\0"


def _forbid_doctype(*_args):
    # XMP has no need for a DTD. Stop before any entity declaration.
    raise ValueError("Unexpected XML doctype")


def invalid_xmp(data):
    """Offset of the first malformed standard XMP packet, or None.

    Parse only the APP1 payload (bounded by its 16-bit segment length).
    Leave EXIF, opaque APP1 and extended XMP chunks alone.
    """
    for marker, start, end in header_segments(data):
        if marker != 0xE1 or not data.startswith(XMP, start, end):
            continue
        parser = expat.ParserCreate(namespace_separator=" ")
        parser.StartDoctypeDeclHandler = _forbid_doctype
        try:
            parser.Parse(data[start + len(XMP) : end].rstrip(b"\0"), True)
        except (expat.ExpatError, ValueError, LookupError):
            return start
    return None


def withheld(results, headers, probs, blocks, chunks, inspect, *, vetoes=None):
    """Veto invalid metadata and contested continuations before writing.

    Only unresolved headers can contest a run. A stop or diffuse alternatives
    cannot establish ownership. Reserve physical clusters, not node IDs, to
    cover different boundary hypotheses for the same run.
    """
    flags = dict(vetoes or {})
    owners = {}
    for head, (path, size) in results.items():
        data = b"".join(chunks[i] for i in path)[:size]
        offset = invalid_xmp(data)
        if offset is not None:
            flags[head] = {"reason": "invalid_xmp", "metadata_offset": offset}
            continue
        if head in flags:
            continue
        for a, b in itertools.pairwise(path):
            p = next(logp for node, logp in probs[a] if node == b)
            for block in blocks[b]:
                owners[block] = (head, p)
    # Withholding a claim can expose another unresolved header. Process
    # each once so the decision does not depend on header scan order.
    pending = deque(h for h in headers if h not in results or h in flags)
    while pending:
        other = pending.popleft()
        for i in headers[other]:
            for j, p in probs[i]:
                if j == i or p < MIN_CLAIM_LOGP:
                    continue
                for block in sorted(blocks[j]):
                    if block not in owners:
                        continue
                    head, chosen = owners[block]
                    if head == other or head in flags or p < chosen:
                        continue
                    if inspect((i,), chunks[i])[0] != 0:
                        continue
                    size, _ = inspect((i, j), chunks[i] + chunks[j])
                    if size < 0 or 0 < size <= len(chunks[i]):
                        continue
                    flags[head] = {
                        "reason": "competing_header",
                        "other_header": other,
                        "contested_offset": block,
                    }
                    pending.append(head)
    return flags
