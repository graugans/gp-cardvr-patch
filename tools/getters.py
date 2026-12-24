#!/usr/bin/env python3
"""Find the settings getters and who calls them.

The Generalplus SDK keeps the user settings in one struct and reads each
field through a tiny getter:

    ldr  r3, [pc, #4]
    ldrb r0, [r3, #field]
    bx   lr
    .word <struct address>

Searching for that pattern gives every field; its callers tell what the
field is for. On the Bauhn CWS 100 the struct is at 0x20e508.

    tools/getters.py app.bin 0x20e508
"""

import argparse
import collections
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from armutil import branch_target, u32, words


def getters(data, struct_addr):
    found = {}
    for off in range(0, len(data) - 15, 4):
        if (u32(data, off) == 0xE59F3004
                and u32(data, off + 4) & 0xFFFFF000 == 0xE5D30000
                and u32(data, off + 8) == 0xE12FFF1E
                and u32(data, off + 12) == struct_addr):
            found[off] = u32(data, off + 4) & 0xFFF
    return found


def field_callers(data, found):
    calls = collections.defaultdict(list)
    for off, w in words(data):
        bt = branch_target(off, w)
        if bt and bt[0] in found:
            calls[found[bt[0]]].append(off)
    return calls


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("image")
    p.add_argument("struct", type=lambda s: int(s, 0))
    a = p.parse_args(argv)
    d = Path(a.image).read_bytes()
    found = getters(d, a.struct)
    calls = field_callers(d, found)
    for g, field in sorted(found.items(), key=lambda x: x[1]):
        refs = ", ".join(hex(c) for c in calls.get(field, []))
        print(f"field {field:#04x} getter {g:#x}  called from {refs or '-'}")


if __name__ == "__main__":
    main()
