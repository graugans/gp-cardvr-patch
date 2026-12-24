#!/usr/bin/env python3
"""Which code touches which register? Lists [base, #offset] accesses to a range.

Follows registers loaded from a literal pool (``ldr rN, =0xd0800000``) through
simple ``add``/``sub`` with an immediate, inside straight-line code, and prints
every load or store relative to them. Good enough to map the register writes
of small driver functions (setters like ``str r0, [r3, #0x310]``).

    tools/regacc.py app.bin 0xd0800000 0xd0900000          # CDSP
    tools/regacc.py app.bin 0xd0800000 0xd0900000 --summary

Needs capstone (``uv run --with capstone tools/regacc.py ...``).
"""

import argparse
import os
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from armutil import u32

CODE_END = 0x1043E0  # end of code in the CWS 100 program


def accesses(data, lo, hi, end=CODE_END):
    from capstone import CS_ARCH_ARM, CS_MODE_ARM, Cs
    from capstone.arm import ARM_OP_IMM, ARM_OP_MEM, ARM_OP_REG

    md = Cs(CS_ARCH_ARM, CS_MODE_ARM)
    md.detail = True
    regs = {}
    for off in range(0, min(end, len(data)) & ~3, 4):
        ins = next(md.disasm(data[off:off + 4], off), None)
        if ins is None:
            regs.clear()
            continue
        m, ops = ins.mnemonic, ins.operands
        if m.startswith(("push", "pop")) or m == "bx":
            regs.clear()
            continue
        if m.startswith("b") and not m.startswith("bic"):
            continue
        if (m.startswith("ldr") and len(ops) == 2 and ops[1].type == ARM_OP_MEM
                and ins.reg_name(ops[1].mem.base) == "pc"):
            lit = off + 8 + ops[1].mem.disp
            if 0 <= lit <= len(data) - 4:
                v = u32(data, lit)
                if lo <= v < hi:
                    regs[ops[0].reg] = v
                else:
                    regs.pop(ops[0].reg, None)
                continue
        for o in ops:
            if o.type == ARM_OP_MEM and o.mem.base in regs and o.mem.index == 0:
                yield off, m, regs[o.mem.base] + o.mem.disp, ins.op_str
        if ops and ops[0].type == ARM_OP_REG and not m.startswith(("st", "cmp", "cmn", "tst", "teq")):
            r = ops[0].reg
            if (m in ("add", "sub") and len(ops) == 3 and ops[1].type == ARM_OP_REG
                    and ops[1].reg in regs and ops[2].type == ARM_OP_IMM):
                step = ops[2].imm if m == "add" else -ops[2].imm
                regs[r] = regs[ops[1].reg] + step
            else:
                regs.pop(r, None)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("image")
    p.add_argument("lo", type=lambda s: int(s, 16))
    p.add_argument("hi", type=lambda s: int(s, 16))
    p.add_argument("--summary", action="store_true", help="count accesses per register")
    a = p.parse_args(argv)
    data = Path(a.image).read_bytes()
    found = list(accesses(data, a.lo, a.hi))
    if a.summary:
        for addr, n in sorted(Counter(addr for _, _, addr, _ in found).items()):
            print(f"{addr:#010x} {n}")
        return
    for off, m, addr, ops in found:
        print(f"{off:#07x} {m:7s} {addr:#010x}  {ops}")


if __name__ == "__main__":
    main()
