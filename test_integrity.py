import io

import pytest
from PIL import Image

from baseline.carve import scan_offset
from phase6.demo import sample
from phase6.forensics import annotate, batch, standalone


def flip(data, pos, mask=1):
    changed = bytearray(data)
    changed[pos] ^= mask
    return bytes(changed)


def test_two_valid_encodings_one_bit_apart():
    data = sample(9)
    assert standalone(data)["decodes"]
    start = scan_offset(data)
    # The same observed bytes can represent a valid file or a corrupted one.
    assert any(standalone(flip(data, start + j))["decodes"] for j in range(64))
    assert standalone(data[:-2]) == {"decodes": False}
    for bad in (b"\0", bytes(4), b"\0\0\0\x03a", bytes([255]) * 4):
        with pytest.raises(ValueError):
            list(batch(io.BytesIO(bad)))


@pytest.mark.parametrize(
    "mode, size", [("RGB", (197, 195)), ("L", (402, 128)), ("RGB", (32, 32))]
)
def test_warning_is_advisory(tmp_path, mode, size):
    buf = io.BytesIO()
    Image.new(mode, size).save(buf, format="JPEG")
    data = buf.getvalue()
    path = tmp_path / "sample.candidate"
    path.write_bytes(data)
    item = standalone(data)
    assert item["detail"]["supported"] == (min(size) >= 48)
    from phase6.screen import screen

    row = {
        "name": path.name,
        "status": "review",
        "warning": True,
        "reason": "prior",
        "visual_check": screen(data),
    }
    annotate([row, {"status": "rejected"}], tmp_path)
    assert row["warning"] and row["forensics"]["prior_warning"]
    assert row["status"] == "review" and path.read_bytes() == data


@pytest.fixture
def signing():
    pytest.importorskip("cryptography")
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    return Ed25519PrivateKey.generate()


def test_byte_exact_correction(signing):
    from phase6.protect import PREFIX, SIZE, protect, restore

    # Two legal comment segments push the scan past the parity chunk boundary.
    ref = sample(1)
    ref = ref[:2] + 2 * (b"\xff\xfe\x80\x02" + bytes(32768)) + ref[2:]
    sealed = protect(ref, signing)
    public = signing.public_key()
    offset = sealed.index(PREFIX)
    assert restore(sealed, public)[0] == ref
    for n in [0, 1, 65535, 65536, offset - 1, offset, len(ref) - 1]:
        for bit in range(8):
            i = n if n < offset else n + SIZE
            got, proof = restore(flip(sealed, i, 1 << bit), public)
            assert got == ref and proof["status"] == "verified_repair"
            assert proof["correction"] == {
                "original_offset": n,
                "input_offset": i,
                "xor_mask": 1 << bit,
            }


def test_bad_evidence_refused(signing, tmp_path):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    from phase6.protect import PREFIX, SIZE, protect, restore, run

    ref = sample(4)
    sealed = protect(ref, signing)
    with pytest.raises(ValueError):
        protect(sealed, signing)
    with pytest.raises(ValueError):
        restore(sealed, Ed25519PrivateKey.generate().public_key())
    offset = sealed.index(PREFIX)
    for item in [
        ref,
        sealed[:-1],
        sealed + PREFIX,
        flip(sealed, 0, 3),
        flip(flip(flip(sealed, 11), 12), 13),
        *(flip(sealed, offset + i) for i in range(SIZE)),
    ]:
        with pytest.raises(ValueError):
            restore(item, signing.public_key())
    keys = tmp_path / "keys"
    run("keygen", keys)
    assert (keys / "signing.key").stat().st_mode & 0o077 == 0
    src = tmp_path / "source.jpg"
    src.write_bytes(ref)
    with pytest.raises(FileExistsError):
        run("protect", key=keys / "signing.key", source=src, out=src)
    assert src.read_bytes() == ref


def test_allocated_clusters_never_used(signing):
    from phase6.protect import protect
    from phase6.signed_volume import extents

    data = protect(sample(1), signing)
    assert list(extents(data, bytes(32))) == [(0, len(data))]
    assert not list(extents(data, b"\x01" + bytes(31)))
    assert not list(extents(data, b"\x04" + bytes(31)))
    assert not list(extents(data[1:], bytes(32)))
