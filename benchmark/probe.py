"""Read-only benchmark smoke probe launched inside the reader's filesystem."""

import json
import sys

from recover import NTFS


def check_keys(keys):
    for name in keys:
        try:
            with open(name, "rb"):
                raise RuntimeError("Private key visible to reader")
        except (FileNotFoundError, PermissionError):
            pass
    return len(keys)


def scan():
    with open("/volume.img", "rb") as disk:
        fs = NTFS(disk)
        bits = fs.mft.get("$Bitmap").open().read()
        disk.seek(0)
        starts = 0
        for i, block in enumerate(iter(lambda: disk.read(fs.cluster_size), b"")):
            if not bits[i // 8] & (1 << (i % 8)) and block.startswith(b"\xff\xd8\xff"):
                starts += 1
    return starts


if __name__ == "__main__":
    print(json.dumps(check_keys(sys.argv[1:]) if len(sys.argv) > 1 else scan()))
