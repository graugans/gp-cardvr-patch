#!/usr/bin/env python3
"""Disassemble a range of an ARM (A32) image word by word.

PC-relative literals are resolved and, if they point at a string, the
string is shown. Words that do not decode are printed as `.word`, so data
in the middle of code does not stop the listing.

Needs capstone:  uv run --with capstone tools/armdis.py app.bin 0x3c 0x140
"""

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from armutil import cstring, ldr_literal, u32


def main(argv=None):
    from capstone import CS_ARCH_ARM, CS_MODE_ARM, Cs

    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("image")
    p.add_argument("start", type=lambda s: int(s, 16))
    p.add_argument("end", type=lambda s: int(s, 16))
    p.add_argument("--base", type=lambda s: int(s, 0), default=0,
                   help="load address of the image (default 0)")
    a = p.parse_args(argv)
    d = Path(a.image).read_bytes()
    md = Cs(CS_ARCH_ARM, CS_MODE_ARM)
    for off in range(a.start - a.base, a.end - a.base, 4):
        addr = off + a.base
        insn = next(md.disasm(d[off:off + 4], addr), None)
        if insn is None:
            print(f"{addr:#8x}: .word    {u32(d, off):#x}")
            continue
        note = ""
        lit = ldr_literal(off, u32(d, off))
        if lit is not None and 0 <= lit <= len(d) - 4:
            v = u32(d, lit)
            s = cstring(d, v - a.base)
            note = f"  ; ={v:#x}" + (f" {s!r}" if s else "")
        print(f"{addr:#8x}: {insn.mnemonic:8s} {insn.op_str}{note}")


if __name__ == "__main__":
    main()
