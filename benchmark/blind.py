"""Expose only one fixture and runtime files to a Linux reader process."""

import json
import subprocess
import sys
from pathlib import Path


def sandbox(image, forbidden):
    runtime = {Path("/usr"), Path(sys.prefix), Path(sys.base_prefix)}
    if any(
        key.resolve().is_relative_to(d.resolve()) for d in runtime for key in forbidden
    ):
        raise ValueError("Store answer keys outside Python runtime directories")
    command = [
        "bwrap",
        "--unshare-user",
        "--unshare-pid",
        "--die-with-parent",
        "--cap-drop",
        "ALL",
        "--clearenv",
        "--dev",
        "/dev",
        "--symlink",
        "usr/lib",
        "/lib",
        "--symlink",
        "usr/lib64",
        "/lib64",
    ]
    for d in sorted(runtime):
        if d == Path("/usr") or not d.is_relative_to("/usr"):
            command += ["--ro-bind", str(d), str(d)]
    here = Path(__file__).resolve().parent
    command += [
        "--ro-bind",
        str(image),
        "/volume.img",
        "--ro-bind",
        str(here.parent / "recover.py"),
        "/recover.py",
    ]
    return command


def reader(image, forbidden):
    command = sandbox(image, forbidden) + [
        "--ro-bind",
        str(Path(__file__).with_name("probe.py")),
        "/probe.py",
        sys.executable,
        "-B",
        "/probe.py",
    ]
    # Only the access test sees private filenames, which can contain hashes.
    # The image scan runs in a fresh process with no answer-key arguments.
    for key in forbidden:
        if not key.is_file():
            raise ValueError("Missing isolation test key")
    check = subprocess.run(
        command + [str(key.resolve()) for key in forbidden],
        check=True,
        stdout=subprocess.PIPE,
        text=True,
    )
    result = subprocess.run(command, check=True, stdout=subprocess.PIPE, text=True)
    return {"headers": json.loads(result.stdout), "denied": json.loads(check.stdout)}
