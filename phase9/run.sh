#!/usr/bin/env bash
# One local Studio process serves the page and executes reader jobs on loopback.
set -euo pipefail
studio=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
parent=$(dirname -- "$studio")
export PATH="$PATH:/usr/sbin:/sbin"
if [[ $(basename -- "$studio") != phase9 ]]; then
    echo "Keep this directory named phase9 so Python can import the application." >&2
    exit 1
fi

for tool in python3.12 make cc mkntfs; do
    if ! command -v "$tool" >/dev/null; then
        echo "Missing $tool. See phase9/README.md for the Ubuntu packages." >&2
        exit 1
    fi
done

# Prefer the shared reader in a normal checkout. A folder-only download can
# use the last Phase 8 source tree, checked before any downloaded code runs.
core=$parent
if [[ ! -f "$core/phase8/requirements.txt" || ! -f "$core/phase6/reader.py" ]]; then
    core="$studio/.runtime"
    if [[ ! -d "$core" ]]; then
        echo "Standalone Studio folder. Fetching the shared Q-Recover reader once from GitHub."
        tmp=$(mktemp -d "$studio/.runtime.XXXXXXXX")
        trap 'rm -rf -- "$tmp"' EXIT
        git init -q "$tmp"
        git -C "$tmp" fetch -q --depth=1 --no-tags \
            https://github.com/sudip-005/Q-Recover.git refs/heads/phase-8
        expected=15d285722daf212420633faabbe5af73c4c73118
        if [[ $(git -C "$tmp" rev-parse 'FETCH_HEAD^{tree}') != "$expected" ]]; then
            echo "The shared reader revision changed. Use a full main checkout." >&2
            exit 1
        fi
        git -C "$tmp" checkout -q --detach FETCH_HEAD
        mv -T -- "$tmp" "$core"
        trap - EXIT
    fi
fi

venv="$studio/.venv"
if [[ ! -x "$venv/bin/python" ]]; then
    python3.12 -m venv "$venv"
fi
lock="$core/phase8/requirements.txt"
if ! cmp -s "$lock" "$venv/installed-requirements.txt"; then
    "$venv/bin/python" -m pip install --disable-pip-version-check -r "$lock"
    "$venv/bin/python" -m pip check
    cp -- "$lock" "$venv/installed-requirements.txt"
fi
make -C "$core" baseline/decoder.so
if ! command -v photorec >/dev/null; then
    echo "Optional PhotoRec lane unavailable. Install testdisk to enable it." >&2
fi

cd -- "$parent"
export PYTHONPATH="$core:$parent"
if [[ ${1:-} == --test ]]; then
    shift
    exec "$venv/bin/python" -m pytest -q -rs "$studio/tests" "$@"
fi
exec "$venv/bin/python" -m phase9.serve "$@"
