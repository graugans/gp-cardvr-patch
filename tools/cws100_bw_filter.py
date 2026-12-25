#!/usr/bin/env python3
"""Turn "Gothic Style" into a high-contrast black and white (Bauhn CWS 100 only).

    tools/cws100_bw_filter.py gp_cardvr_upgrade.bin out.bin [--contrast medium]

Changes numbers in the program, no new code: saturation and colour cast of
that filter become 0, and it gets its own tone curve. The curve replaces one
that only an effect without a button uses (0x588fc). Then the program is packed
again. The input may already have other sounds or another start screen.

Use at your own risk: a program that does not start can only be repaired with
a clip on the flash chip, see docs/flash-dump.md.
"""
import argparse
import hashlib
import struct
import sys
import zlib
from pathlib import Path

from armutil import gpzp_app

APP_SHA256 = "a64be69b028ced779fd3ea7509288cb634e1233426ed6eea93c62e5b18bbc685"
HEADER, STREAM, RES_BASE = 0x10000, 0x10200, 0xE0000
END_SECTOR = HEADER + 0x2E
CURVE, GOTHIC_CURVE = 0xEB420, 0xEB520

# address: (old word, new word)
WORDS = {
    0x581F4: (0xE3A0200C, 0xE3A02000),  # mov r2, #12 -> #0: saturation, set A
    0x581FC: (0xE3E01001, 0xE3A01000),  # mvn r1, #1 (-2) -> mov r1, #0: cast Cr
    0x58200: (0xE3A00005, 0xE3A00000),  # mov r0, #5 -> #0: cast Cb
    0x58208: (0xE3A0200C, 0xE3A02000),  # the same for set B
    0x5820C: (0xE3E01001, 0xE3A01000),
    0x58214: (0xE3A00005, 0xE3A00000),
    0x58294: (GOTHIC_CURVE, CURVE),     # pointer to the tone curve
}

# (input, output) points of the tone curve
CONTRAST = {
    "medium": [(0, 0), (32, 0), (64, 20), (80, 44), (96, 80), (112, 120), (128, 148),
               (144, 167), (176, 187), (208, 207), (232, 229), (255, 253)],
    "strong": [(0, 0), (44, 0), (64, 10), (80, 30), (96, 68), (112, 116), (128, 152),
               (144, 174), (176, 196), (208, 213), (232, 232), (255, 253)],
}


def tone_curve(points):
    """256 bytes through the points, monotone cubic (harmonic mean slopes)."""
    xs, ys = zip(*points)
    n = len(xs)
    h = [xs[i + 1] - xs[i] for i in range(n - 1)]
    m = [(ys[i + 1] - ys[i]) / h[i] for i in range(n - 1)]
    t = [m[0]] + [2 * a * b / (a + b) if a * b > 0 else 0 for a, b in zip(m, m[1:])] + [m[-1]]
    out = bytearray()
    for x in range(256):
        i = max(0, min(n - 2, sum(x >= v for v in xs) - 1))
        u = (x - xs[i]) / h[i]
        y = ((2 * u**3 - 3 * u**2 + 1) * ys[i] + (u**3 - 2 * u**2 + u) * h[i] * t[i]
             + (3 * u**2 - 2 * u**3) * ys[i + 1] + (u**3 - u**2) * h[i] * t[i + 1])
        out.append(max(0, min(255, round(y))))
    return bytes(out)


def patch_app(app, curve):
    app = bytearray(app)
    for off, (old, new) in WORDS.items():
        if struct.unpack_from("<I", app, off)[0] != old:
            raise ValueError(f"unexpected code at {off:#x}")
        struct.pack_into("<I", app, off, new)
    app[CURVE:CURVE + 256] = curve
    return bytes(app)


def pack(fw, app):
    """Firmware with app as program.

    The bootloader only unpacks deflate blocks with fixed Huffman tables. The
    stream is followed by CRC-32 and length of the unpacked program, as in gzip.
    """
    c = zlib.compressobj(9, zlib.DEFLATED, -15, 8, zlib.Z_FIXED)
    block = b"GPZP" + c.compress(app) + c.flush() + struct.pack("<II", zlib.crc32(app), len(app))
    end = (STREAM - HEADER + len(block) + 511) // 512
    if HEADER + end * 512 > RES_BASE:
        raise ValueError("program does not fit")
    old_end = HEADER + struct.unpack_from("<I", fw, END_SECTOR)[0] * 512
    out = bytearray(fw)
    out[STREAM:old_end] = bytes(old_end - STREAM)
    out[STREAM:STREAM + len(block)] = block
    struct.pack_into("<I", out, END_SECTOR, end)
    return bytes(out)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("firmware")
    p.add_argument("out")
    p.add_argument("--contrast", choices=CONTRAST, default="strong")
    a = p.parse_args(argv)
    fw = Path(a.firmware).read_bytes()
    app, start, _ = gpzp_app(fw, HEADER)
    if start != STREAM or hashlib.sha256(app).hexdigest() != APP_SHA256:
        raise SystemExit("error: not the program this patch was made for")
    new = patch_app(app, tone_curve(CONTRAST[a.contrast]))
    out = pack(fw, new)
    if gpzp_app(out, HEADER)[0] != new or out[RES_BASE:] != fw[RES_BASE:] or len(out) != len(fw):
        raise SystemExit("error: self-check failed, nothing written")
    with open(a.out, "xb") as f:
        f.write(out)
    print(f"{sum(x != y for x, y in zip(app, new))} bytes of the program changed")
    print(f"written {a.out} (sha256 {hashlib.sha256(out).hexdigest()})")


if __name__ == "__main__":
    sys.exit(main())
