"""Convenience entry point: ``python3 main.py run --goal "..."``.

With no arguments it runs the default goal on the happy path.
"""

import sys

from agent.__main__ import main

if __name__ == "__main__":
    argv = sys.argv[1:]
    if not argv or argv[0].startswith("-"):
        argv = ["run", *argv]
    sys.exit(main(argv))
