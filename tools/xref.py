#!/usr/bin/env python3
"""Who uses an address? Finds literal-pool words and the LDRs that load them.

Typical use: a debug string sits at 0xe74d8, which function prints it?

    tools/xref.py app.bin 0xe74d8
"""

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from armutil import ldr_uses, words


def xrefs(data, targets):
    pools = [(off, w) for off, w in words(data) if w in targets]
    loads = [(off, lit, v) for off, lit, v in ldr_uses(data) if v in targets]
    return pools, loads


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("image")
    p.add_argument("address", nargs="+", type=lambda s: int(s, 16))
    a = p.parse_args(argv)
    pools, loads = xrefs(Path(a.image).read_bytes(), set(a.address))
    for off, w in pools:
        print(f"word {w:#x} at {off:#x}")
    for off, lit, v in loads:
        print(f"ldr  {v:#x} at {off:#x} (literal at {lit:#x})")


if __name__ == "__main__":
    main()
