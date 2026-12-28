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


def test_signed_restore_command_and_no_failed_output(signing, tmp_path):
    from phase6.protect import run

    keys = tmp_path / "keys"
    run("keygen", keys)
    src, protected, dest = [tmp_path / k for k in ["a.jpg", "b.jpg", "c.jpg"]]
    src.write_bytes(sample(8))
    run("protect", key=keys / "signing.key", source=src, out=protected)
    original = protected.read_bytes()
    protected.write_bytes(flip(original, 0, 3))
    with pytest.raises(ValueError):
        run("restore", key=keys / "trusted.pub", source=protected, out=dest)
    assert not dest.exists()
    protected.write_bytes(flip(original, 0))
    report = run("restore", key=keys / "trusted.pub", source=protected, out=dest)
    assert (
        dest.read_bytes() == src.read_bytes() and report["status"] == "verified_repair"
    )


def test_protected_disk_reads_without_touching_input(signing, tmp_path):
    import shutil

    from benchmark.volume import BLOCK, allocated, bitmap, format_volume
    from phase6.protect import protect
    from phase6.signed_volume import recover

    if not shutil.which("mkntfs"):
        pytest.skip("Needs mkntfs")
    source = tmp_path / "fixture.img"
    format_volume(source)
    bits = bitmap(source)
    base = next(
        j
        for j in range(1, 3800)
        if not any(allocated(bits, c) for c in range(j, j + 100))
    )
    pub = tmp_path / "trusted.pub"
    pub.write_bytes(signing.public_key().public_bytes_raw())
    with source.open("r+b") as f:
        for i, mask in enumerate([0, 1, 3]):
            f.seek((base + 30 * i) * BLOCK)
            f.write(flip(protect(sample(i), signing), 0, mask))
    before = source.read_bytes()
    out = tmp_path / "out"
    report = recover(source, pub, out)
    assert report["failed_verifications"] == 1
    assert [r["status"] for r in report["outputs"]] == [
        "verified_original",
        "verified_repair",
    ]
    assert [(out / r["name"]).read_bytes() for r in report["outputs"]] == [
        sample(0),
        sample(1),
    ]
    with pytest.raises(FileExistsError):
        recover(source, pub, out)
    assert source.read_bytes() == before


def test_unverified_decisions_and_missing_controls_cannot_pass(signing):
    from phase7.report73 import check_alert, fragments, signed

    with pytest.raises(ValueError):
        check_alert(
            {
                "detail": {"supported": False, "alert": False},
                "old": True,
                "alert": False,
            }
        )
    entry = {
        "references": {"1": "a"},
        "outcomes": [{"header": 1, "target": True, "status": "complete"}],
    }
    with pytest.raises(ValueError):
        fragments([{"clean": entry}], "clean")
    with pytest.raises(ValueError):
        signed(
            [
                {
                    "ref": "abc",
                    "stored": "def",
                    "header": 4096,
                    "intact_control": True,
                    "refused": {
                        "wrong_key": True,
                        "two_bits": True,
                        "record_damage": True,
                    },
                    "export": {
                        "original_sha256": "bogus",
                        "input_sha256": "def",
                        "header": 4096,
                    },
                    "exact": True,
                }
            ]
        )
