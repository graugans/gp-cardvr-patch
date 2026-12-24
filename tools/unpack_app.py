#!/usr/bin/env python3
"""Unpack the program (GPZP, raw deflate) from gp_cardvr_upgrade.bin.

The result is the memory image the bootloader places at address 0.

    tools/unpack_app.py gp_cardvr_upgrade.bin app.bin
"""

import argparse
import hashlib
from pathlib import Path

from armutil import gpzp_app


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("firmware")
    p.add_argument("out")
    p.add_argument("--header", type=lambda s: int(s, 0), default=0x10000,
                   help="offset of the GPCODEROM header (default 0x10000)")
    a = p.parse_args(argv)
    fw = Path(a.firmware).read_bytes()
    app, start, end = gpzp_app(fw, a.header)
    Path(a.out).write_bytes(app)
    print(f"GPZP stream {start:#x}..{end:#x} ({end - start - 4} bytes packed)")
    print(f"{a.out}: {len(app)} bytes, sha256 {hashlib.sha256(app).hexdigest()}")
    print(f"free after stream: {0xE0000 - end} bytes up to 0xE0000 (CWS 100 layout)")


if __name__ == "__main__":
    main()
