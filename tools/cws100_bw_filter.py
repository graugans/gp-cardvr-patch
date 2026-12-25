#!/usr/bin/env python3
"""Turn "Gothic Style" into a high-contrast black and white (Bauhn CWS 100 only).

    tools/cws100_bw_filter.py gp_cardvr_upgrade.bin out.bin
        [--contrast medium] [--name Graphite] [--with-5mp | --with-native | --only-native | --only-wide]
        [--noise-filter low|off] [--jpeg-quality 97] [--sharpening 50] [--gold] [--chrome] [--orwo] [--hp5]
        [--800t] [--velvia]

Changes numbers in the program, no new code: saturation and colour cast of
that filter become 0, and it gets its own tone curve. The curve replaces one
that only an effect without a button uses (0x588fc). Then the program is packed
again. The input may already have other sounds or another start screen.

--name changes the filter name on the display. --with-5mp adds 5 MP to the
sizes that a short press of ON/OFF steps through (8, 12, 20, 48, 5, 8 ...). The
firmware already knows that size, only the button skips it. --with-native also
turns the unused 3 MP into 1856x1392, the size of the source image, so that
nothing is enlarged (8, 12, 20, 48, native, 5, 8 ...). The display says 3M.
--only-native always uses that size and turns the short press of ON/OFF off.
--only-wide does the same with 2304x1728 from a larger part of the sensor.

--noise-filter, --jpeg-quality and --sharpening act on all photos, not only on this filter.

--gold turns Dog Eye into a warm look after Kodak Gold, --chrome turns Beauty
into a cool, contrasty one after Ektachrome 64, --orwo turns Soft into a muted
one with greenish shadows after ORWO Wolfen NC 500, --hp5 gives Black and White
bright midtones and open shadows after Ilford HP5, --800t turns Retro into a cool
one for lamp light after CineStill 800T, --velvia turns Sunset into a vivid one
after Fuji Velvia. All are approximations by eye.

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

# The button counts down 3 (8 MP), 2, 1, 0 (48 MP) and then starts again at 3;
# 4 is 5 MP.
SIZE_WRAP = {0x3287C: (0x03A00003, 0x03A00004)}  # moveq r0, #3 -> #4

# 5 is 3 MP (2048x1536), here with the size of the source image
SIZE_NATIVE = {
    0x3287C: (0x03A00003, 0x03A00005),  # moveq r0, #3 -> #5
    0xE6BC: (0xE3A01B02, 0xE3A01D1D),   # mov r1, #2048 -> #1856
    0xE6C0: (0xE3A02C06, 0xE3A02E57),   # mov r2, #1536 -> #1392
}

# The getter of the size setting always returns 5, the key goes back to the loop
SIZE_ONLY_NATIVE = {k: v for k, v in SIZE_NATIVE.items() if k != 0x3287C} | {
    0x247CC: (0xE5D30010, 0xE3A00005),  # ldrb r0, [r3, #16] -> mov r0, #5
    0x3286C: (0xEBFFC7D5, 0xEAFFFDCC),  # bl 0x247c8 -> b 0x31fa4
}

# Same, but with a larger part of the sensor (2328x1748 pixels) as source image
SIZE_ONLY_WIDE = SIZE_ONLY_NATIVE | {
    0xE6B4: (0xE3A00D1D, 0xE3A00C09),   # mov r0, #1856 -> #2304: source
    0xE6B8: (0xE3A03E57, 0xE3A03D1B),   # mov r3, #1392 -> #1728
    0xE6BC: (0xE3A01B02, 0xE3A01C09),   # mov r1, #2048 -> #2304: photo
    0xE6C0: (0xE3A02C06, 0xE3A02D1B),   # mov r2, #1536 -> #1728
    0xE6D4: (0xE3A03D1D, 0xE3A03C09),   # mov r3, #1856 -> #2304: output of the ISP
    0xE6D8: (0xE3A0CE57, 0xE3A0CD1B),   # mov ip, #1392 -> #1728
    0xE8978: (0x204D3320, 0x204D3420),  # label on the display: " 3M " -> " 4M "
}

# Noise filter: in the dark the firmware raises its strength (3, 3) and level (1
# or 2); in daylight it uses 0. Smoothing of the colours is separate and stays.
NOISE_LOW = {
    0x4E710: (0xE3A00002, 0xE3A00000),  # mov r0, #2 -> #0: level, darkest mode
    0x4E734: (0xE1A01007, 0xE3A01000),  # mov r1, r7 -> #0: strength
    0x4E738: (0xE1A00007, 0xE3A00000),  # mov r0, r7 -> #0
    0x4EBE8: (0xE1A00007, 0xE3A00000),  # the same for the two modes before it
    0x4EC0C: (0xE3A00003, 0xE3A00000),
    0x4ED2C: (0xE1A00007, 0xE3A00000),
    0x4ED50: (0xE3A00003, 0xE3A00000),
    0x55404: (0xE3A0C003, 0xE3A0C000),  # mov ip, #3 -> #0: start values
    0x5541C: (0xE5CD300B, 0xE5CDC00B),  # strb r3 -> ip
    0x55420: (0xE5CD300D, 0xE5CDC00D),
}
NOISE_OFF = NOISE_LOW | {
    0x55414: (0xE5CD3008, 0xE5CDC008),  # strb r3 -> ip: enable bit at the start
    0x4EFC4: (0xE1A00009, 0xE3A00000),  # mov r0, sb -> #0: enable bit later
}
NOISE = {"normal": {}, "low": NOISE_LOW, "off": NOISE_OFF}


def jpeg_quality(q):
    """Best photo quality; the firmware uses 94."""
    if not 94 <= q <= 100:
        raise ValueError("JPEG quality must be 94 to 100")
    return {0x111E8: (0xE3A0305E, 0xE3A03000 | q)}  # mov r3, #94


def sharpening(percent):
    """Sharpening for daylight (70) and darkness (50); steps between are computed."""
    if not 0 <= percent <= 100:
        raise ValueError("sharpening must be 0 to 100 percent")
    day, night = 70 * percent // 100, 50 * percent // 100
    return {0x1AFA7C: (0x462C2C00, day << 24 | 0x2C2C00), 0x1AFA84: (0x32, night)}


# English string 7 in GPRS.PAK: record (length with NUL, offset), then the text
PAK, STRINGS, NAME_ID, OLD_NAME = b"GPRSPAK", 0x68, 7, b"Gothic Style\0"

# Film looks. Curve points are (default output, new output), so they are applied
# on top of the default curve. The matrix has 64 = 1.0, each row adds up to 64.
# Tables: Beauty's own curve, and those of effects that no button selects.
STD_CURVE = 0xEC1AC
LOOKS = {
    "gold": {  # replaces Dog Eye
        "name": (4, b"Dog Eye\0", "Gold"),
        "curve": (0xEB220, [(0, 9), (32, 38), (64, 72), (96, 107), (128, 141), (160, 173),
                            (192, 202), (224, 227), (255, 246)]),
        "matrix": (0xEB634, (79, -9, -6, -11, 75, 0, -8, -12, 84)),
        "words": {
            0x57854: (0xEB220, 0xEB220),        # pointers used below, only checked
            0x57630: (0xEB634, 0xEB634),
            0x56B14: (0xE3E01004, 0xE3A01005),  # cast Cr -5 -> +5, set A
            0x56B20: (0xE282200A, 0xE2822005),  # saturation default + 10 -> + 5
            0x56B24: (0xE283300A, 0xE2833005),
            0x56B28: (0xE3A00019, 0xE3E00009),  # cast Cb +25 -> -10
            0x56B34: (0xE3E01004, 0xE3A01005),  # the same for set B
            0x56B40: (0xE282200A, 0xE2822005),
            0x56B44: (0xE283300A, 0xE2833005),
            0x56B48: (0xE3A00019, 0xE3E00009),
            0x56B54: (0xE59F1064, 0xE59F1CF8),  # curves: pointer at 0x57854
            0x56B58: (0xE59F2064, 0xE59F2CF4),
            0x56B68: (0xE3A00050, 0xE3A0004A),  # warmth 80 -> 74
            0x56B74: (0xE59F204C, 0xE59F2AB4),  # matrix: pointer at 0x57630
        },
    },
    "chrome": {  # replaces Beauty
        "name": (6, b"Beauty\0", "Chrome"),
        "curve": (0xEB320, [(0, 0), (24, 10), (48, 32), (80, 68), (112, 109), (144, 152),
                            (176, 190), (208, 222), (232, 240), (255, 254)]),
        "matrix": (0xEB774, (88, -20, -4, -17, 80, 1, -6, -22, 92)),
        "words": {
            0x57400: (0xEB320, 0xEB320),
            0x57A84: (0xEB648, 0xEB774),
            0x5734C: (0xE1A00004, 0xE3A00004),  # cast Cb 1 -> +4, set A
            0x57358: (0xE282201E, 0xE2822006),  # saturation default + 30 -> + 6
            0x5735C: (0xE283301E, 0xE2833006),
            0x57378: (0xE1A00004, 0xE3A00004),  # the same for set B
            0x5737C: (0xE282201E, 0xE2822006),
            0x57380: (0xE283301E, 0xE2833006),
            0x5739C: (0xE5D303D0, 0xE3A0003E),  # warmth: default (64) -> 62
            0x573A8: (0xE59F204C, 0xE59F26D4),  # matrix: pointer at 0x57A84
        },
    },
    "orwo": {  # replaces Soft; its warmth, 70, stays
        "name": (8, b"Soft\0", "Orwo"),
        "curve": (0xEB860, [(0, 12), (32, 34), (64, 62), (96, 97), (128, 134), (160, 168),
                            (192, 196), (224, 220), (255, 240)]),
        "matrix": (0xEB760, (83, -13, -6, -10, 71, 3, -4, -13, 81)),
        "words": {
            0x588F8: (0xEB860, 0xEB860),
            0x5762C: (0xEB760, 0xEB760),
            0x57BEC: (0xE3A02023, 0xE3A02026),  # saturation 35 -> 38, set A
            0x57BF4: (0xE3A0100C, 0xE3E01003),  # cast Cr +12 -> -4
            0x57BF8: (0xE3E00011, 0xE3E00003),  # cast Cb -18 -> -4
            0x57C00: (0xE3A02023, 0xE3A02026),  # the same for set B
            0x57C08: (0xE3A0100C, 0xE3E01003),
            0x57C0C: (0xE3E00011, 0xE3E00003),
            0x57C18: (0xE59F1064, 0xE59F1CD8),  # curves: pointer at 0x588f8
            0x57C1C: (0xE59F2064, 0xE59F2CD4),
            0x57C38: (0xE59F204C, 0xE51F2614),  # matrix: pointer at 0x5762c
        },
    },
    "hp5": {  # replaces Black and White: only the curve changes
        "name": (2, b"Black and White\0", "HP5"),
        "curve": (0xEBA20, [(0, 6), (24, 18), (48, 44), (80, 90), (112, 134), (144, 170),
                            (176, 197), (208, 218), (232, 231), (255, 245)]),
        "words": {
            0x55D6C: (0xEBA20, 0xEBA20),
            0x56734: (0xE59F1064, 0xE51F19D0),  # curves: pointer at 0x55d6c
            0x56738: (0xE59F2064, 0xE51F29D4),
        },
    },
    "800t": {  # replaces Retro
        "name": (3, b"Retro\0", "800T"),
        "curve": (0xEB520, [(0, 8), (24, 24), (48, 46), (80, 80), (112, 118), (144, 155),
                            (176, 187), (208, 214), (232, 231), (255, 247)]),
        "matrix": (0xEB788, (85, -16, -5, -16, 75, 5, -8, -9, 81)),
        "words": {
            0x571E4: (0xEB520, 0xEB520),
            0x569AC: (0xEB520, 0xEB788),
            0x57144: (0xE3A0202D, 0xE3A0202C),  # saturation 45 -> 44, set A
            0x5714C: (0xE3A01002, 0xE3E01004),  # cast Cr +2 -> -5
            0x57150: (0xE3E00007, 0xE3A00007),  # cast Cb -8 -> +7
            0x57158: (0xE3A0202D, 0xE3A0202C),  # the same for set B
            0x5715C: (0xE3A01002, 0xE3E01004),
            0x57164: (0xE3E00007, 0xE3A00007),
            0x57180: (0xE3A0005A, 0xE3A00036),  # warmth 90 -> 54
            0x5718C: (0xE59F204C, 0xE51F27E8),  # matrix: pointer at 0x569ac
        },
    },
    "velvia": {  # replaces Sunset
        "name": (5, b"Sunset\0", "Velvia"),
        "curve": (0xEB648, [(0, 0), (24, 8), (48, 30), (80, 70), (112, 114), (144, 156),
                            (176, 194), (208, 225), (232, 242), (255, 254)]),
        "matrix": (0xEB79C, (87, -19, -4, -21, 85, 0, -6, -23, 93)),
        "words": {
            0x58B18: (0xEB420, 0xEB648),
            0x586E0: (0x200B88, 0xEB79C),
            0x58410: (0xE2811016, 0xE2811002),  # cast Cr +22 -> +2, set A
            0x58414: (0xE2822028, 0xE2822014),  # saturation default + 40 -> + 20
            0x58418: (0xE2833028, 0xE2833014),
            0x5841C: (0xE2400012, 0xE2400000),  # cast Cb -18 -> 0
            0x58438: (0xE2811016, 0xE2811002),  # the same for set B
            0x5843C: (0xE2822028, 0xE2822014),
            0x58440: (0xE2833028, 0xE2833014),
            0x58444: (0xE2400012, 0xE2400000),
            0x58464: (0xE3A00046, 0xE3A00042),  # warmth 70 -> 66
            0x58450: (0xE59F1064, 0xE59F16C0),  # curves: pointer at 0x58b18
            0x58454: (0xE59F2064, 0xE59F26BC),
            0x58470: (0xE59F204C, 0xE59F2268),  # matrix: pointer at 0x586e0
        },
    },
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


def patch_app(app, curve, extra=None):
    app = bytearray(app)
    for off, (old, new) in (WORDS | (extra or {})).items():
        if struct.unpack_from("<I", app, off)[0] != old:
            raise ValueError(f"unexpected code at {off:#x}")
        struct.pack_into("<I", app, off, new)
    app[CURVE:CURVE + 256] = curve
    return bytes(app)


def patch_look(app, look):
    """Program with a film look: words, tone curve and colour matrix."""
    out = bytearray(app)
    for off, (old, new) in look["words"].items():
        if struct.unpack_from("<I", out, off)[0] != old:
            raise ValueError(f"unexpected code at {off:#x}")
        struct.pack_into("<I", out, off, new)
    addr, points = look["curve"]
    curve = tone_curve(points)
    out[addr:addr + 256] = bytes(curve[x] for x in app[STD_CURVE:STD_CURVE + 256])
    if "matrix" in look:
        addr, matrix = look["matrix"]
        struct.pack_into("<9h", out, addr, *matrix)
    return bytes(out)


def rename(fw, name, name_id=NAME_ID, old=OLD_NAME):
    """Firmware with another name for a filter, at most as long as the old one."""
    text = name.encode("ascii") + b"\0"
    if not name.isprintable() or not 1 < len(text) <= len(old):
        raise ValueError(f"name must have 1 to {len(old) - 1} printable ASCII characters")
    entry = fw.index(PAK, RES_BASE)
    pak = RES_BASE + struct.unpack_from("<I", fw, entry + 20)[0] * 512
    record = pak + struct.unpack_from("<I", fw, pak + STRINGS)[0] + name_id * 8
    length, _, off = struct.unpack_from("<HHI", fw, record)
    if fw[pak + off:pak + off + length] != old:
        raise ValueError("filter name not found")
    out = bytearray(fw)
    struct.pack_into("<H", out, record, len(text))
    out[pak + off:pak + off + length] = text.ljust(length, b"\0")
    return bytes(out)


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
    p.add_argument("--name", help="new name of the filter on the display")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--with-5mp", dest="sizes", action="store_const", const=SIZE_WRAP,
                   help="add 5 MP to the photo sizes")
    g.add_argument("--with-native", dest="sizes", action="store_const", const=SIZE_NATIVE,
                   help="add 5 MP and 1856x1392 without enlarging")
    g.add_argument("--only-native", dest="sizes", action="store_const", const=SIZE_ONLY_NATIVE,
                   help="always 1856x1392, no switching")
    g.add_argument("--only-wide", dest="sizes", action="store_const", const=SIZE_ONLY_WIDE,
                   help="always 2304x1728 from a larger part of the sensor, no switching")
    p.add_argument("--noise-filter", choices=NOISE, default="normal",
                   help="low: always as in daylight, off: no noise filter")
    p.add_argument("--jpeg-quality", type=int, default=94, metavar="94..100")
    p.add_argument("--gold", action="store_true", help="Dog Eye becomes Gold")
    p.add_argument("--chrome", action="store_true", help="Beauty becomes Chrome")
    p.add_argument("--orwo", action="store_true", help="Soft becomes Orwo")
    p.add_argument("--hp5", action="store_true", help="Black and White becomes HP5")
    p.add_argument("--800t", action="store_true", help="Retro becomes 800T")
    p.add_argument("--velvia", action="store_true", help="Sunset becomes Velvia")
    p.add_argument("--sharpening", type=int, default=100, metavar="PERCENT",
                   help="0 to 100 percent of the original strength")
    a = p.parse_args(argv)
    fw = Path(a.firmware).read_bytes()
    app, start, _ = gpzp_app(fw, HEADER)
    if start != STREAM or hashlib.sha256(app).hexdigest() != APP_SHA256:
        raise SystemExit("error: not the program this patch was made for")
    if a.name is not None:
        try:
            fw = rename(fw, a.name)
        except ValueError as e:
            raise SystemExit(f"error: {e}")
    try:
        extra = ((a.sizes or {}) | NOISE[a.noise_filter] | jpeg_quality(a.jpeg_quality)
                 | sharpening(a.sharpening))
    except ValueError as e:
        raise SystemExit(f"error: {e}")
    new = patch_app(app, tone_curve(CONTRAST[a.contrast]), extra)
    for key in LOOKS:
        if getattr(a, key):
            name_id, old, name = LOOKS[key]["name"]
            fw, new = rename(fw, name, name_id, old), patch_look(new, LOOKS[key])
    out = pack(fw, new)
    if gpzp_app(out, HEADER)[0] != new or out[RES_BASE:] != fw[RES_BASE:] or len(out) != len(fw):
        raise SystemExit("error: self-check failed, nothing written")
    with open(a.out, "xb") as f:
        f.write(out)
    print(f"{sum(x != y for x, y in zip(app, new))} bytes of the program changed")
    print(f"written {a.out} (sha256 {hashlib.sha256(out).hexdigest()})")


if __name__ == "__main__":
    sys.exit(main())
