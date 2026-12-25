import os
import struct
import sys
import unittest
import zlib

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))

import cws100_bw_filter as bw
from armutil import gpzp_app


def firmware():
    """Minimal firmware: program header, resource table, string pack."""
    fw = bytearray(bw.RES_BASE + 0x1000)
    fw[bw.HEADER:bw.HEADER + 13] = b"GP\x01\x00GPCODEROM"
    struct.pack_into("<I", fw, bw.HEADER + 0x17, 1)
    struct.pack_into("<I", fw, bw.END_SECTOR, 4)
    fw[bw.RES_BASE + 24:bw.RES_BASE + 31] = bw.PAK
    struct.pack_into("<I", fw, bw.RES_BASE + 44, 2)
    pak = bw.RES_BASE + 1024
    struct.pack_into("<I", fw, pak + bw.STRINGS, 0x101)
    struct.pack_into("<HHI", fw, pak + 0x101 + 56, 13, 0, 0x180)
    fw[pak + 0x180:pak + 0x192] = b"Gothic Style\0Soft\0"
    return bytes(fw), pak


def program():
    app = bytearray(0x1B0000)
    for off, (old, _) in (bw.WORDS | bw.SIZE_NATIVE | bw.SIZE_ONLY_NATIVE | bw.SIZE_ONLY_WIDE | bw.NOISE_OFF
                          | bw.jpeg_quality(94) | bw.sharpening(100)).items():
        struct.pack_into("<I", app, off, old)
    return bytes(app)


class BwFilterTest(unittest.TestCase):
    def test_curves(self):
        for points in bw.CONTRAST.values():
            curve = bw.tone_curve(points)
            self.assertEqual(len(curve), 256)
            self.assertEqual(list(curve), sorted(curve))
            for x, y in points:
                self.assertEqual(curve[x], y)

    def test_sizes_only_when_asked(self):
        app, curve = program(), bytes(256)
        off = 0x3287C
        self.assertEqual(bw.patch_app(app, curve)[off:off + 4], app[off:off + 4])
        got = struct.unpack_from("<I", bw.patch_app(app, curve, bw.SIZE_WRAP), off)[0]
        self.assertEqual(got, 0x03A00004)
        for sizes in (bw.SIZE_NATIVE, bw.SIZE_ONLY_NATIVE, bw.SIZE_ONLY_WIDE):
            native = bw.patch_app(app, curve, sizes)
            for off, (_, new) in sizes.items():
                self.assertEqual(struct.unpack_from("<I", native, off)[0], new)

    def test_wide_size(self):
        def value(word):
            rot = (word >> 8 & 15) * 2
            return ((word & 255) >> rot | (word & 255) << (32 - rot)) & 0xFFFFFFFF
        words = bw.SIZE_ONLY_WIDE
        self.assertEqual([struct.pack("<I", w) for w in words[0xE8978]], [b" 3M ", b" 4M "])
        for off, size in ((0xE6B4, 2304), (0xE6B8, 1728), (0xE6BC, 2304), (0xE6C0, 1728),
                          (0xE6D4, 2304), (0xE6D8, 1728)):
            old, new = words[off]
            self.assertEqual(value(new), size)
            self.assertEqual(new >> 12, old >> 12)  # same instruction, same register

    def test_noise_and_quality(self):
        app, curve = program(), bytes(256)
        for extra in (bw.NOISE_LOW, bw.NOISE_OFF, bw.jpeg_quality(97), bw.sharpening(50)):
            new = bw.patch_app(app, curve, extra)
            for off, (_, word) in extra.items():
                self.assertEqual(struct.unpack_from("<I", new, off)[0], word)
        self.assertEqual(bw.jpeg_quality(97)[0x111E8][1], 0xE3A03061)
        for old, new in bw.sharpening(100).values():
            self.assertEqual(old, new)
        self.assertEqual([w for _, w in bw.sharpening(50).values()], [0x232C2C00, 25])
        with self.assertRaises(ValueError):
            bw.sharpening(101)
        for q in (93, 101):
            with self.assertRaises(ValueError):
                bw.jpeg_quality(q)

    def test_looks(self):
        app = bytearray(program())
        for look in bw.LOOKS.values():
            for off, (old, _) in look["words"].items():
                struct.pack_into("<I", app, off, old)
        app[bw.STD_CURVE:bw.STD_CURVE + 256] = bytes(range(256))
        for look in bw.LOOKS.values():
            new = bw.patch_look(bytes(app), look)
            addr, matrix = look.get("matrix", (None, (64, 0, 0) * 3))
            if addr:
                self.assertEqual(struct.unpack_from("<9h", new, addr), matrix)
            self.assertEqual([sum(matrix[i:i + 3]) for i in (0, 3, 6)], [64] * 3)
            curve = look["curve"][0]
            self.assertEqual(new[curve:curve + 256], bw.tone_curve(look["curve"][1]))
            for off, (_, word) in look["words"].items():
                self.assertEqual(struct.unpack_from("<I", new, off)[0], word)
                if word >> 16 in (0xE59F, 0xE51F):  # ldr rX, [pc, #n] or [pc, #-n]
                    n = word & 0xFFF if word >> 16 == 0xE59F else -(word & 0xFFF)
                    target = struct.unpack_from("<I", new, off + 8 + n)[0]
                    self.assertIn(target, (curve, addr))
        with self.assertRaises(ValueError):
            bw.patch_look(program(), bw.LOOKS["gold"])

    def test_unexpected_code(self):
        with self.assertRaises(ValueError):
            bw.patch_app(bytes(0xEC000), bytes(256))

    def test_rename(self):
        fw, pak = firmware()
        new = bw.rename(fw, "Graphite")
        self.assertEqual(len(new), len(fw))
        self.assertEqual(new[pak + 0x180:pak + 0x192], b"Graphite\0\0\0\0\0Soft\0")
        self.assertEqual(struct.unpack_from("<HHI", new, pak + 0x101 + 56), (9, 0, 0x180))
        for bad in ("", "Thirteen char", "a\nb", "Grün"):
            with self.assertRaises(ValueError):
                bw.rename(fw, bad)

    def test_pack(self):
        fw, _ = firmware()
        app = program()
        out = bw.pack(fw, app)
        got, start, end = gpzp_app(out, bw.HEADER)
        self.assertEqual((got, start), (app, bw.STREAM))
        self.assertEqual(out[bw.STREAM + 4] & 7, 3)  # last block, fixed Huffman
        self.assertEqual(struct.unpack_from("<II", out, end), (zlib.crc32(app), len(app)))
        self.assertEqual(out[bw.RES_BASE:], fw[bw.RES_BASE:])


if __name__ == "__main__":
    unittest.main()
