"""Measure the actual executable inside the namespace, excluding Bubblewrap."""

import os
import sys

if __name__ == "__main__":
    pid = os.posix_spawn(sys.argv[1], sys.argv[1:], dict(os.environ))
    _, status, usage = os.wait4(pid, 0)
    with open("/out/peak.txt", "x") as f:
        print(usage.ru_maxrss, file=f)
    sys.exit(0 if status == 0 else 1)
