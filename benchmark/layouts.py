"""Physical layouts. Each map lists volume cluster numbers in logical file order."""

import random

from .volume import BLOCK, SIZE, allocated

CASES = ("two", "four", "eight", "reordered", "interleaved", "missing", "ordinary")


def clusters(length):
    return (length + BLOCK - 1) // BLOCK


def pieces(n, k):
    return [range(i * n // k, (i + 1) * n // k) for i in range(k)]


def layout(case, lengths, bits, seed):
    """Keep one or more free guard clusters between physical fragments."""
    k = {"two": 2, "eight": 8}.get(case, 4)
    rng = random.Random(seed)
    order = list(range(len(lengths)))
    rng.shuffle(order)
    files = [[None] * clusters(length) for length in lengths]
    if any(len(row) < k for row in files):
        raise ValueError("Too few clusters for requested fragments")
    runs = [pieces(len(row), k) for row in files]
    sequence = [(i, j) for i in order for j in range(k)]
    if case == "interleaved":
        sequence = [(i, j) for j in range(k) for i in order]
    elif case == "shuffled":
        # An extra stress test outside the seven fixed pilot layouts.
        for i, row in enumerate(files):
            cuts = [0, *sorted(rng.sample(range(1, len(row)), k - 1)), len(row)]
            runs[i] = [range(cuts[j], cuts[j + 1]) for j in range(k)]
        sequence = []
        for j in range(k):
            rng.shuffle(order)
            sequence.extend((i, j) for i in order)
    elif case == "reordered":
        sequence = [(i, j) for i in order for j in (0, 2, 1, 3)]
    cursor = 1
    for i, j in sequence:
        run = runs[i][j]
        cursor += rng.randint(1, 3)
        while cursor + len(run) < SIZE // BLOCK:
            if all(not allocated(bits, c) for c in range(cursor, cursor + len(run))):
                break
            cursor += 1
        else:
            raise ValueError("Insufficient space")
        for index in run:
            files[i][index] = cursor
            cursor += 1
    return files


def lost(case, row):
    return pieces(len(row), 4)[1] if case == "missing" else ()


def verify_map(files, lengths, bits):
    seen = set()
    if len(files) != len(lengths):
        raise ValueError("Map count mismatch")
    for row, length in zip(files, lengths):
        if len(row) != clusters(length):
            raise ValueError("Wrong map length")
        for n in row:
            if (
                type(n) is not int
                or not 0 < n < SIZE // BLOCK
                or n in seen
                or allocated(bits, n)
            ):
                raise ValueError("Invalid, reused or allocated cluster")
            seen.add(n)


def transfer(image, case, files, photos, write=False):
    """Overlay controlled data or independently compare every mapped byte."""
    for row, data in zip(files, photos, strict=True):
        missing = lost(case, row)
        for index, cluster in enumerate(row):
            fragment = data[index * BLOCK : (index + 1) * BLOCK]
            if index in missing:
                fragment = bytes(len(fragment))
            start = cluster * BLOCK
            if write:
                image[start : start + len(fragment)] = fragment
            elif image[start : start + len(fragment)] != fragment:
                raise ValueError("Unexpected content in a mapped cluster")
