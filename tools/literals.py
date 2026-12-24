#!/usr/bin/env python3
"""Histogram of the constants code loads, by address block.

Peripheral registers show up as clusters (e.g. 0xC00x_xxxx, 0xD08x_xxxx on
the GPCV1167B). With --strings each block lists keywords from debug strings
used in the same functions, which hints at what the block is.

    tools/literals.py app.bin --min 0xc0000000 --strings
"""

import argparse
import bisect
import collections
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from armutil import cstring, ldr_uses

KEYWORDS = re.compile(
    r"\w*(?:sd|usb|spi|jpeg|cdsp|mipi|tft|rtc|adc|dac|dma|timer|gpio|i2c|"
    r"sccb|scaler|h264|pwm|uart|csi|wdt|clk|pll|audio|key|power|sensor)\w*",
    re.IGNORECASE)


def histogram(data, lo, hi, block_bits=16, end=None):
    uses = list(ldr_uses(data, 0, end))
    blocks = collections.defaultdict(list)
    for off, _, v in uses:
        if lo <= v < hi:
            blocks[v >> block_bits << block_bits].append(off)
    return uses, blocks


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("image")
    p.add_argument("--min", type=lambda s: int(s, 0), default=0x80000000)
    p.add_argument("--max", type=lambda s: int(s, 0), default=0xFFFFFFFF)
    p.add_argument("--code-end", type=lambda s: int(s, 0),
                   help="only scan code below this offset")
    p.add_argument("--strings", action="store_true",
                   help="show keywords of strings within ±0x400 of each use")
    a = p.parse_args(argv)
    d = Path(a.image).read_bytes()
    uses, blocks = histogram(d, a.min, a.max, end=a.code_end)
    strs = [(off, cstring(d, v)) for off, _, v in uses]
    strs = [(o, s) for o, s in strs if s]
    soffs = [o for o, _ in strs]
    for base in sorted(blocks):
        offs = blocks[base]
        line = f"{base:#010x} {len(offs):5d}"
        if a.strings:
            kw = collections.Counter()
            for o in offs:
                i = bisect.bisect_left(soffs, o - 0x400)
                j = bisect.bisect_right(soffs, o + 0x400)
                for _, s in strs[i:j]:
                    kw.update(m.lower() for m in KEYWORDS.findall(s))
            line += "  " + ", ".join(f"{k}({n})" for k, n in kw.most_common(5))
        print(line)


if __name__ == "__main__":
    main()
