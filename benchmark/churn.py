"""Mixed NTFS writes, deletion, allocator fragmentation and partial reuse."""

import random
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from dissect.ntfs import NTFS

from .volume import BLOCK, SIZE, allocated, bitmap, unlink_files


def workload(image, paths, seed, *, tight=False):
    """Only call on a disposable, freshly formatted benchmark image."""
    rng = random.Random(seed)

    def free():
        bits = bitmap(image)
        return sum(not allocated(bits, i) for i in range(SIZE // BLOCK - 1))

    def put(source, name):
        subprocess.run(
            ["ntfscp", image, source, "/" + name], check=True, capture_output=True
        )

    with TemporaryDirectory() as d:
        filler = Path(d) / "temporary"

        def write(name, n):
            filler.write_bytes(rng.randbytes(n * BLOCK))
            put(filler, name)

        # Separate small temporary files with retained documents, then fill
        # the remaining space. Delete the temporary files to leave holes.
        needed = sum((p.stat().st_size + BLOCK - 1) // BLOCK for p in paths)
        holes = []
        space = 0
        while space < needed + 128:
            n = rng.randint(4, 7) if tight else rng.randint(3, 10)
            name = f"tmp{len(holes)}.bin"
            write(name, n)
            write(f"keep{len(holes)}.dat", rng.randint(2, 8))
            holes.append(name)
            space += n
        write("archive.dat", free() - (16 if tight else 30))
        unlink_files(image, holes)
        names = [f"snap{i}.jpg" for i in range(len(paths))]
        for p, name in zip(paths, names, strict=True):
            put(p, name)
        with image.open("rb") as f:
            fs = NTFS(f)
            maps = []
            for name, p in zip(names, paths, strict=True):
                rec = fs.mft.get(name)
                if rec.open().read() != p.read_bytes():
                    raise ValueError("Live file differs from original")
                maps.append(
                    [a + i for a, length in rec.dataruns() for i in range(length)]
                )
        unlink_files(image, names)
        bits = bitmap(image)
        if any(allocated(bits, n) for row in maps for n in row):
            raise ValueError("Target did not become free")
        # Force a mix of intact and reused regions, retaining the replacement files.
        budget = needed // 2
        for i, n in enumerate([budget // 3, budget // 3, budget - 2 * (budget // 3)]):
            write(f"later{i}.bin", n)
        return maps
