"""NTFS fixture operations. Only the builder writes to fresh temporary images."""

import ctypes as c
import os
import subprocess

from dissect.ntfs import NTFS

from recover import volume_bitmap

BLOCK = 4096
SIZE = 16 * 1024**2


def format_volume(path):
    with path.open("xb") as f:
        f.truncate(SIZE)
    subprocess.run(
        ["mkntfs", "-F", "-Q", "-c", str(BLOCK), path], check=True, capture_output=True
    )


def bitmap(path):
    with path.open("rb") as f:
        volume = NTFS(f)
        if volume.cluster_size != BLOCK:
            raise ValueError("Unexpected cluster size")
        return volume_bitmap(volume,path.stat().st_size)


def allocated(bits, cluster):
    return bool(bits[cluster // 8] & (1 << (cluster % 8)))


def unlink_files(path, names):
    """Use the Linux ntfs-3g 89 ABI to unlink root files without a FUSE mount."""
    lib = c.CDLL("libntfs-3g.so.89", use_errno=True)
    ptr, string = c.c_void_p, c.c_char_p

    def api(name, result, *args):
        fn = getattr(lib, name)
        fn.argtypes, fn.restype = args, result
        return fn

    mount = api("ntfs_mount", ptr, string, c.c_ulong)
    lookup = api("ntfs_pathname_to_inode", ptr, ptr, ptr, string)
    delete = api("ntfs_delete", c.c_int, ptr, string, ptr, ptr, string, c.c_uint8)
    close = api("ntfs_umount", c.c_int, ptr, c.c_int)
    volume = mount(os.fsencode(path), 0)
    if not volume:
        raise OSError(c.get_errno(), "NTFS mount failed")
    try:
        for name in names:
            absolute = b"/" + name.encode("ascii")
            # ntfs_delete consumes both inode handles.
            inode = lookup(volume, None, absolute)
            root = lookup(volume, None, b"/")
            if (
                not inode
                or not root
                or delete(
                    volume, absolute, inode, root, name.encode("utf-16le"), len(name)
                )
            ):
                raise OSError(c.get_errno(), f"Cannot unlink {name}")
    finally:
        if close(volume, 0):
            raise OSError(c.get_errno(), "NTFS unmount failed")


def ordinary(path, originals):
    """Write files, snapshot actual extents, then delete the targets."""
    names = [f"p{i:03d}.jpg" for i in range(len(originals))]
    for name, original in zip(names, originals):
        subprocess.run(
            ["ntfscp", path, original, "/" + name], check=True, capture_output=True
        )
    maps = []
    with path.open("rb") as f:
        volume = NTFS(f)
        for name, original in zip(names, originals):
            record = volume.mft.get(name)
            if record.open().read() != original.read_bytes():
                raise ValueError("NTFS write mismatch")
            maps.append(
                [lcn + i for lcn, count in record.dataruns() for i in range(count)]
            )
    unlink_files(path, names)
    with path.open("rb") as f:
        volume = NTFS(f)
        for name in names:
            try:
                volume.mft.get(name)
            except FileNotFoundError:
                continue
            raise ValueError("Directory entry still exists")
    return maps
