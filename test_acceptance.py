"""Phase 4.2 regressions. No audit hashes, coordinates or external photos."""

import math

import pytest

np = pytest.importorskip("numpy")

from baseline.carve import continuity
from phase4.acceptance import XMP, invalid_xmp, withheld
from phase4.reader import BLOCK, search
from test_phase1 import sample


def app1(payload):
    return b"\xff\xe1" + (len(payload) + 2).to_bytes(2, "big") + payload


def packet(payload):
    photo = sample()
    return photo[:2] + app1(payload) + photo[2:]


@pytest.mark.parametrize(
    "payload",
    [
        XMP
        + b'<?xpacket begin=""?><x:xmpmeta xmlns:x="adobe:ns:meta/"/>  <?xpacket end="w"?>',
        XMP + b"<meta>valid</meta>\0",
        b"Exif\0\0opaque",
        b"http://ns.adobe.com/xmp/extension/\0binary\x80",
    ],
)
def test_other_app1_and_valid_xmp(payload):
    assert invalid_xmp(packet(payload)) is None


@pytest.mark.parametrize(
    "text",
    [
        b"<x>\xff</x>",
        b"<x>",
        b"",
        b"<x/>\x00garbage",
        b'<!DOCTYPE x [<!ENTITY a "x">]><x>&a;</x>',
        b'<!DOCTYPE x SYSTEM "unused"><x/>',
    ],
)
def test_malformed_or_unsafe_xmp(text):
    assert invalid_xmp(packet(XMP + text)) == 6


def test_every_packet_checked():
    img = packet(XMP + b"<x/>")
    data = img[:2] + app1(b"Exif\0\0opaque") + app1(XMP + b"<broken>") + img[2:]
    assert invalid_xmp(data) == data.index(XMP)


@pytest.mark.parametrize("bad_first_block", [True, False])
def test_metadata_veto_precedes_export(tmp_path, bad_first_block):
    # A random overwrite inside metadata can pass ordinary image decoding.
    data = packet(XMP + b"<a>\xff</a>")
    if not bad_first_block:
        data = data[:2] + app1(b"Exif\0\0" + bytes(BLOCK)) + data[2:]
    assert continuity(data)[0] == len(data)
    padded = data.ljust((len(data) + BLOCK - 1) // BLOCK * BLOCK, b"\0")
    g = {"spans": np.array([[0, len(padded)]]), "edges": np.array([[0], [0]])}
    records, _ = search(padded, g, np.zeros(1), tmp_path)
    assert records[0]["reason"] == "invalid_xmp"
    assert not list(tmp_path.glob("*.jpg"))
    if bad_first_block:
        assert records[0]["status"] == "rejected" and not list(tmp_path.iterdir())
    else:
        assert records[0]["status"] == "partial"
        assert (tmp_path / records[0]["name"]).read_bytes() == data[:BLOCK]


def test_conflict_with_unresolved_header_never_writes_a_complete_file(tmp_path):
    photo = sample()
    # Two plausible but different headers. Both can precede the same tail.
    second = bytearray(photo[:BLOCK])
    second[14] ^= 1  # JFIF density field, invisible to the entropy decoder
    raw = photo[:BLOCK] + bytes(second) + photo[BLOCK:]
    assert continuity(raw[BLOCK:])[0] == len(photo)
    g = {
        "spans": np.array(
            [[0, BLOCK], [BLOCK, BLOCK], [2 * BLOCK, len(photo) - BLOCK]]
        ),
        "edges": np.array([[0, 0, 1, 1, 2], [0, 2, 1, 2, 2]]),
    }
    records, _ = search(raw, g, np.array([0.0, 3.0, 0.0, 4.0, 0.0]), tmp_path)
    assert records[0]["reason"] == "competing_header"
    assert records[0]["other_header"] == BLOCK
    assert records[0]["contested_offset"] == 2 * BLOCK
    assert all(r["status"] == "partial" for r in records)
    assert not list(tmp_path.glob("*.jpg"))


@pytest.mark.parametrize(
    "prob,state,expect",
    [
        (0.99, 0, True),
        (0.95, 0, True),
        (0.94, 0, False),
        (0.99, -1, False),
        (0.50, 0, False),
    ],
)
def test_conflict_uses_physical_overlap_and_decoder_support(prob, state, expect):
    # Runs 1 and 3 overlap only on their last/first physical cluster.
    flags = withheld(
        {0: ((0, 1), 8)},
        {0: [0], 12: [2]},
        {0: [(1, math.log(0.95))], 2: [(3, math.log(prob)), (2, math.log(1 - prob))]},
        [{0}, {4, 8}, {12}, {8, 16}],
        [b"test"] * 4,
        lambda path, data: (state if len(path) > 1 else 0, 0.0),
    )
    assert bool(flags) == expect
    if expect:
        assert flags[0]["contested_offset"] == 8


def test_resolved_header_does_not_compete():
    assert not withheld(
        {0: ((0, 1), 8), 12: ((2,), 4)},
        {0: [0], 12: [2]},
        {0: [(1, math.log(0.8))], 2: [(1, math.log(0.99))]},
        [{0}, {4}, {12}],
        [b"test"] * 3,
        lambda *_: pytest.fail("Resolved header must not compete"),
    )


def test_weak_interest_does_not_displace_a_valid_claim():
    flags = withheld(
        {0: ((0, 1), 8)},
        {0: [0], 8: [2]},
        {0: [(1, math.log(0.2))], 2: [(1, math.log(0.6)), (2, math.log(0.4))]},
        [{0}, {4}, {8}],
        [b"test"] * 3,
        lambda *_: pytest.fail("Weak competitor should not be probed"),
    )
    assert not flags


def test_two_possible_claimants_resolve_independently_of_header_order():
    results = {0: ((0, 1), 8), 8: ((2, 3), 8)}
    links = {
        0: [(1, math.log(0.7))],
        2: [(3, math.log(0.01)), (1, math.log(0.98))],
        4: [(3, math.log(0.99))],
    }
    headers = {0: [0], 8: [2], 16: [4]}
    for order in (headers, dict(reversed(list(headers.items())))):
        flags = withheld(
            results,
            order,
            links,
            [{i * 4} for i in range(5)],
            [b"test"] * 5,
            lambda *_: (0, 0.0),
        )
        assert flags[8]["other_header"] == 16
        assert flags[0]["other_header"] == 8
