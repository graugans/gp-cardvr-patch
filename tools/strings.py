#!/usr/bin/env python3
"""Printable strings with their offset, like `strings -t x`.

    tools/strings.py app.bin | grep -i sensor
"""

import argparse
import re
from pathlib import Path


def find(data, minlen=6):
    for m in re.finditer(rb"[\x20-\x7e]{%d,}" % minlen, data):
        yield m.start(), m.group().decode("ascii")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("file")
    p.add_argument("-n", type=int, default=6, help="minimum length (default 6)")
    a = p.parse_args(argv)
    for off, s in find(Path(a.file).read_bytes(), a.n):
        print(f"{off:#08x} {s}")


if __name__ == "__main__":
    main()
