#!/usr/bin/env python3
"""Find every B/BL to the given functions, with constant arguments.

For each call the eight instructions before it are scanned for
`mov`/`mvn rN, #imm` into r0–r3. A later `bl` or another write to the
register resets it to '?'. With --no-args capstone is not needed.

    uv run --with capstone tools/calls.py app.bin 0x555e4
"""

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from armutil import branch_target, words


def callers(data, targets):
    for off, w in words(data):
        bt = branch_target(off, w)
        if bt and bt[0] in targets:
            yield off, bt[0], bt[1]


def const_args(data, off, md, window=8):
    regs = {}
    for p in range(max(0, off - 4 * window), off, 4):
        insn = next(md.disasm(data[p:p + 4], p), None)
        if insn is None:
            continue
        ops = [o.strip() for o in insn.op_str.split(",")]
        if insn.mnemonic in ("mov", "mvn") and len(ops) == 2 and ops[1].startswith("#"):
            v = int(ops[1][1:], 0)
            v = v if insn.mnemonic == "mov" else ~v
            regs[ops[0]] = v - (1 << 32) if v >= 1 << 31 else v
        elif insn.mnemonic == "bl":
            regs = {}
        elif ops and ops[0] in ("r0", "r1", "r2", "r3"):
            regs[ops[0]] = "?"
    return [regs.get(r, "?") for r in ("r0", "r1", "r2", "r3")]


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("image")
    p.add_argument("function", nargs="+", type=lambda s: int(s, 16))
    p.add_argument("--no-args", action="store_true", help="do not decode arguments")
    a = p.parse_args(argv)
    d = Path(a.image).read_bytes()
    md = None
    if not a.no_args:
        from capstone import CS_ARCH_ARM, CS_MODE_ARM, Cs
        md = Cs(CS_ARCH_ARM, CS_MODE_ARM)
    for off, t, link in callers(d, set(a.function)):
        line = f"{'bl' if link else 'b '} {t:#x} from {off:#x}"
        if md:
            line += f"  r0-r3 = {const_args(d, off, md)}"
        print(line)


if __name__ == "__main__":
    main()
