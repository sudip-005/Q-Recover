import csv
import io
import shutil
from zipfile import ZipFile

import pytest

from phase8.release import MANIFEST, PREFIX, acceptable, collect, pack
from phase8.tables import RESULTS, check_tables, groups, load, screening


def test_public_rebuild():
    check_tables()
    assert len(groups(RESULTS / "phase8/groups.csv")) == 21


@pytest.mark.parametrize(
    "change", ["omit", "repeat", "denominator", "approval", "negative"]
)
def test_group_rejections(tmp_path, change):
    rows = list(csv.reader((RESULTS / "phase8/groups.csv").read_text().splitlines()))
    if change == "omit":
        rows.pop()
    elif change == "repeat":
        rows.append(rows[-1])
    elif change == "denominator":
        rows[1][4] = "71"
    elif change == "approval":
        rows[3][10] = "0"
    else:
        rows[-1][8] = "-1"
    dest = tmp_path / "counts.csv"
    with dest.open("w", newline="") as f:
        csv.writer(f).writerows(rows)
    with pytest.raises(ValueError):
        groups(dest)


def test_invalid_blind_error_rate():
    r = load(RESULTS / "phase73/results.json")
    r["blind_automatic_error_rate"] = 0
    with pytest.raises(ValueError):
        screening(r)


def test_inconsistent_screening():
    r = load(RESULTS / "phase73/results.json")
    r["overall"]["screen"]["single"]["quiet"] -= 1
    with pytest.raises(ValueError):
        screening(r)


@pytest.mark.parametrize(
    "name",
    [
        "../keys.txt",
        "/foo.py",
        "phase7/private/trial.json",
        "data/file.txt",
        "x.jpg",
        "signing.key",
        "disk.img",
        "extracted.npz",
        "phase7/../secret.txt",
        "folder\\x.py",
    ],
)
def test_release_path_rejections(name):
    assert not acceptable(name)


def test_release_is_repeatable_and_uses_only_pinned_files(tmp_path):
    items = collect()
    blob = pack(items)
    assert pack(dict(reversed(list(items.items())))) == blob
    with ZipFile(io.BytesIO(blob)) as z:
        assert not z.testzip()
        z.extractall(tmp_path)
    extracted = tmp_path / PREFIX
    (extracted / "local.json").write_text("untracked")
    assert collect(extracted) == items
    (extracted / "phase6/reader.py").write_text("# modified")
    with pytest.raises(ValueError, match="mismatch"):
        collect(extracted)
    (extracted / MANIFEST).write_text("")
    with pytest.raises(ValueError, match="Missing release"):
        collect(extracted)


@pytest.mark.skipif(not shutil.which("mkntfs"), reason="Requires NTFS formatting")
def test_standalone_demo(tmp_path):
    from phase8.demo import demo

    page = demo(tmp_path / "study")
    text = page.read_text()
    assert "/*DATA*/" not in text and "default-src 'none'" in text
    assert text.count("data:image/jpeg;base64,") == 2
    assert text.count('"after": "rejected"') == 1
