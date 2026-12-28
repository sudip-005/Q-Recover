#!/usr/bin/env bash
# Maintainers only. Linux x86-64 with Zig 0.13.0, CMake 3.31.6, make and binutils.
# Pass a downloaded libjpeg-turbo_3.1.3.orig.tar.gz. Nothing is installed.
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd -P)
src=$(realpath "$1")
echo "3a13a5ba767dc8264bc40b185e41368a80d5d5f945944d1dbaa4b2fb0099f4e5  $src" | sha256sum --check
out=$PWD/decoder.dll
if [[ -e "$out" ]]; then
    echo "Run in an empty build folder." >&2
    exit 1
fi
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
cd "$work"
tar -xzf "$src"
export SOURCE_DATE_EPOCH=1767225600
cmake -S libjpeg-turbo-3.1.3 -B obj -DCMAKE_INSTALL_PREFIX=/opt/turbo \
    -DCMAKE_SYSTEM_NAME=Windows -DCMAKE_SYSTEM_PROCESSOR=x86_64 \
    -DCMAKE_C_COMPILER="$(command -v zig)" \
    -DCMAKE_C_COMPILER_ARG1="cc -target x86_64-windows-gnu" \
    -DCMAKE_RC_COMPILER=/usr/bin/true -DCMAKE_AR=/usr/bin/ar \
    -DCMAKE_RANLIB=/usr/bin/ranlib -DCMAKE_TRY_COMPILE_TARGET_TYPE=STATIC_LIBRARY \
    -DCMAKE_BUILD_TYPE=Release -DWITH_SIMD=OFF -DWITH_TURBOJPEG=OFF \
    -DENABLE_SHARED=OFF -DWITH_TOOLS=OFF -DWITH_TESTS=OFF
cmake --build obj --target jpeg-static -j4
printf 'EXPORTS\ninspect_prefix\nblock_edge_profile\nvalid_preview\n' >decoder.def
zig cc -target x86_64-windows-gnu -O2 -s -shared -Iobj -Ilibjpeg-turbo-3.1.3/src \
    "$root/baseline/decoder.c" obj/libjpeg.a decoder.def -o decoder.dll
cp decoder.dll "$out"
sha256sum "$out" "$root/phase9/windows/decoder.dll"
