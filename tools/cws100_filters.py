#!/usr/bin/env python3
"""Print the image processor parameters of every filter (Bauhn CWS 100 only).

Every effect function calls 0x555e4 and 0x55660 (CDSP commands
0x30000015/16, "YbYcSatHue") with (A, B, C, D): A colour cast Cb, B colour
cast Cr (both measured on test photos), C = D saturation (32 = 1.0). "std" is the camera default
loaded at run time. 0x559a0 (command 0x3000002f) sets the warmth x: the white
balance multiplies red by x/64 and blue by 64/x. Tone curve (pointer at
ctx+0x179c) and colour matrix (pointer at ctx+0x1794) are not decoded here.

The tool groups all calls by function, so it also lists effects that no
button selects. Addresses are for the firmware with SHA-256
998915b6…71dfe9ac; other firmware needs its own table.

    uv run --with capstone tools/cws100_filters.py app.bin
"""

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from armutil import ldr_literal, u32
from calls import callers

# The eight effects of the manual (Standard has no function). The other
# effect functions hang off the same dispatcher (0x31b18) and the settings
# menu code; the FILTER key was not seen to reach them.
FILTERS = {
    0x565A0: "Black and White", 0x56FE4: "Retro", 0x569B0: "Dog Eye",
    0x5829C: "Sunset", 0x571E8: "Beauty", 0x580A0: "Gothic Style",
    0x57A8C: "Soft",
}
HELPERS = {0x555E4: "set A", 0x55660: "set B"}  # two parameter sets
WARMTH = 0x559A0


def func_start(data, off, limit=0x400):
    """Entry of the function containing off.

    The nearest preceding `push {..., lr}`; the effect functions start one
    word earlier with `cmp r0, #imm` (on/off flag), which is included.
    """
    for p in range(off, max(0, off - limit), -4):
        w = u32(data, p)
        if w & 0xFFFF0000 == 0xE92D0000 and w & (1 << 14):
            if p >= 4 and u32(data, p - 4) & 0xFFFFF000 == 0xE3500000:
                return p - 4
            return p
    return None


def args_before(data, off, md, window=10):
    """r0–r3 before a call: immediates, '[lit+n]' loads, or '?'."""
    regs, base = {}, {}
    for p in range(off - 4 * window, off, 4):
        insn = next(md.disasm(data[p:p + 4], p), None)
        if insn is None:
            continue
        ops = [o.strip() for o in insn.op_str.split(",")]
        m = insn.mnemonic
        if m == "bl":
            regs, base = {}, {}
        elif m.startswith("ldr") and "[pc" in insn.op_str:
            lit = ldr_literal(p, u32(data, p))
            base[ops[0]] = u32(data, lit)
            regs[ops[0]] = hex(u32(data, lit))
        elif m in ("mov", "mvn") and len(ops) == 2 and ops[1].startswith("#"):
            v = int(ops[1][1:], 0)
            v = v if m == "mov" else ~v
            regs[ops[0]] = v - (1 << 32) if v >= 1 << 31 else v
        elif m == "mov" and len(ops) == 2:
            regs[ops[0]] = regs.get(ops[1], "?")
        elif m.startswith("ldr") and len(ops) >= 2 and ops[1].strip("[") in base:
            regs[ops[0]] = "std"
        elif m in ("add", "sub") and len(ops) == 3 and ops[2].startswith("#"):
            v = int(ops[2][1:], 0)
            regs[ops[0]] = f"{regs.get(ops[1], '?')}{'+' if m == 'add' else '-'}{v}"
        elif ops and ops[0] in ("r0", "r1", "r2", "r3"):
            regs[ops[0]] = "?"
    return [regs.get(r, "?") for r in ("r0", "r1", "r2", "r3")]


def main(argv=None):
    from capstone import CS_ARCH_ARM, CS_MODE_ARM, Cs

    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("image")
    a = p.parse_args(argv)
    d = Path(a.image).read_bytes()
    md = Cs(CS_ARCH_ARM, CS_MODE_ARM)
    groups = {}
    for off, t, _ in sorted(callers(d, {*HELPERS, WARMTH})):
        groups.setdefault(func_start(d, off), []).append((off, t))
    for f in sorted(groups, key=lambda x: x or 0):
        name = FILTERS.get(f, "")
        print(f"{f:#x} {name}" if f is not None else "? (no prologue found)")
        for off, t in groups[f]:
            args = args_before(d, off, md)
            if t == WARMTH:
                x = args[0] if isinstance(args[0], int) else "std"
                print(f"    {off:#x} warmth x = {x}")
            else:
                print(f"    {off:#x} {HELPERS[t]}  A, B, C, D = {args}")

if __name__ == "__main__":
    main()
