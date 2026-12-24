"""Prepare an attributed pilot from the official TensorFlow Flowers archive."""

import hashlib
import io
import tarfile

from PIL import Image

from recover import validate_jpeg

ARCHIVE = "4c54ace7911aaffe13a365c34f650e71dd5bf1be0a58b464e5a7183e3e595d9c"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fingerprint(data):
    with Image.open(io.BytesIO(data)) as photo:
        thumb = photo.convert("L").resize((9, 8), Image.Resampling.LANCZOS)
        return sum(
            (thumb.getpixel((x, y)) > thumb.getpixel((x + 1, y))) << (8 * y + x)
            for x in range(8)
            for y in range(8)
        )


def prepare(archive, keys, seed, count=300):
    with archive.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != ARCHIVE:
            raise ValueError("Expected the pinned flower_photos.tgz archive")
    candidates = {}
    with tarfile.open(archive, "r|gz") as tar:
        for member in tar:
            if member.name == "flower_photos/LICENSE.txt":
                license_text = tar.extractfile(member).read().decode()
            elif member.name.endswith(".jpg") and 32768 <= member.size < 160000:
                candidates[member.name.split("/", 1)[1]] = tar.extractfile(
                    member
                ).read()
    (keys / "LICENSE.txt").write_text(license_text, encoding="utf-8")
    credits = {
        line.split()[0]: line
        for line in license_text.splitlines()
        if " CC-BY by " in line
    }
    selected, authors, pixels, hashes = [], set(), set(), []
    for name in sorted(candidates, key=lambda n: digest(f"{seed}/{n}".encode())):
        credit = credits.get(name, "")
        if "/photos/" not in credit:
            continue
        author = credit.split("/photos/")[-1].split("/")[0].lower()
        if not author or author in authors:
            continue
        data = candidates[name]
        try:
            validate_jpeg(data)
        except (OSError, ValueError):
            continue
        with Image.open(io.BytesIO(data)) as photo:
            pixel_hash = digest(photo.convert("RGB").tobytes())
        dhash = fingerprint(data)
        if pixel_hash in pixels or any((dhash ^ h).bit_count() <= 5 for h in hashes):
            continue
        sha = digest(data)
        (keys / (sha + ".jpg")).write_bytes(data)
        selected.append(
            {
                "sha256": sha,
                "length": len(data),
                "credit": credit,
                "author": author,
                "pixel_hash": pixel_hash,
                "dhash": dhash,
            }
        )
        pixels.add(pixel_hash)
        hashes.append(dhash)
        authors.add(author)
        if len(selected) == count:
            return selected
    raise ValueError("Too few eligible photographs")
