# Native Windows support

For installation and a walkthrough, see the [Studio guide](../README.md). Use the [launcher](../run.cmd) from an extracted ZIP. The Windows backend requires CPython 3.12 x64. Its [package list](requirements.txt) pins the Windows wheels by SHA-256. It uses the same recovery logic and model weights as the Linux service.

## How the Windows build works

- The [decoder loader](__init__.py) checks the x64 DLL before loading it. The DLL contains the same [JPEG probe](../../baseline/decoder.c) and statically linked libjpeg-turbo 3.1.3. The exported functions are inspect_prefix, valid_preview and block_edge_profile.
- The [engine](../backend/engine.py) expands a checked [empty NTFS image](../backend/blank.ntfs.xz) into a fresh temporary file. The template was created with [format_volume](../../benchmark/volume.py) using a 16 MiB file and 4 KiB clusters. Its volume serial number and timestamps stay fixed between trials. The reader parses the NTFS bitmap on every run.
- Studio reports working-set peak memory from the Windows process counters. Timings and memory measurements can differ across platforms.
- In a full checkout the launcher uses the shared code from the parent directory. For an isolated folder, [fetch_reader.py](fetch_reader.py) checks the pinned archive inventory and each selected file before installing the reader locally. No model is trained or updated.
- [Windows CI](../../.github/workflows/studio-windows.yml) runs the integration tests, starts the launcher from extracted archives and verifies the digest after repairing a single flipped bit. The [smoke test](smoke.py) uses an OS-assigned port and suppresses browser launch.

## Rebuilding the DLL

For maintainers using Linux x86-64, install Zig 0.13.0, CMake 3.31.6, make and binutils. In an empty folder, download the [libjpeg-turbo source archive](https://deb.debian.org/debian/pool/main/libj/libjpeg-turbo/libjpeg-turbo_3.1.3.orig.tar.gz). Run the [build script](rebuild.sh) with the archive path as its argument. The script checks the archive, builds the static library without SIMD and writes decoder.dll to the current directory. Compare the printed digests before publishing any changes.

This software is based in part on the work of the Independent JPEG Group. See the [libjpeg-turbo licenses](https://github.com/libjpeg-turbo/libjpeg-turbo/blob/3.1.3/LICENSE.md).
