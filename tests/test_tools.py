import os
import struct
import sys
import unittest
import zlib

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))

import armutil
import getters
import strings
import xref
from calls import callers


def w(*vals):
    return b"".join(struct.pack("<I", v) for v in vals)


class ArmUtilTest(unittest.TestCase):
    def test_ldr_literal(self):
        # ldr r0, [pc, #4] at 0x10 -> literal at 0x10 + 8 + 4
        self.assertEqual(armutil.ldr_literal(0x10, 0xE59F0004), 0x1C)
        # ldr r0, [pc, #-4]
        self.assertEqual(armutil.ldr_literal(0x10, 0xE51F0004), 0x14)
        self.assertIsNone(armutil.ldr_literal(0, 0xE3A00000))  # mov r0, #0

    def test_branch_target(self):
        # bl with offset 1 word at 0x100 -> 0x100 + 8 + 4
        self.assertEqual(armutil.branch_target(0x100, 0xEB000001), (0x10C, True))
        # b backwards by 2 words
        self.assertEqual(armutil.branch_target(0x100, 0xEAFFFFFE), (0x100, False))
        self.assertIsNone(armutil.branch_target(0, 0xFA000000))  # blx

    def test_cstring(self):
        d = b"\0abc\0\x01\x02\0"
        self.assertEqual(armutil.cstring(d, 1), "abc")
        self.assertIsNone(armutil.cstring(d, 5))

    def test_gpzp_app(self):
        app = bytes(range(256)) * 40
        c = zlib.compressobj(9, zlib.DEFLATED, -15)
        z = c.compress(app) + c.flush()
        hdr = bytearray(512)
        hdr[0:13] = b"GP\x01\x00GPCODEROM"
        struct.pack_into("<I", hdr, 0x17, 1)
        fw = bytes(0x10000) + bytes(hdr) + b"GPZP" + z + b"\xff" * 64
        out, start, end = armutil.gpzp_app(fw)
        self.assertEqual(out, app)
        self.assertEqual(start, 0x10200)
        self.assertEqual(end, 0x10204 + len(z))


class ToolsTest(unittest.TestCase):
    # 0x00 ldr r0,[pc,#4] ; 0x04 bl 0x10 ; 0x08 bx lr ; 0x0c .word 0x20 (string)
    # 0x10 getter for field 0x3d of struct 0x20e508 ; 0x20 "hello"
    IMG = (w(0xE59F0004, 0xEB000001, 0xE12FFF1E, 0x20)
           + w(0xE59F3004, 0xE5D3003D, 0xE12FFF1E, 0x20E508)
           + b"hello world\0")

    def test_xref(self):
        pools, loads = xref.xrefs(self.IMG, {0x20})
        self.assertEqual(pools, [(0x0C, 0x20)])
        self.assertEqual(loads, [(0x00, 0x0C, 0x20)])

    def test_callers(self):
        self.assertEqual(list(callers(self.IMG, {0x10})), [(0x04, 0x10, True)])

    def test_getters(self):
        found = getters.getters(self.IMG, 0x20E508)
        self.assertEqual(found, {0x10: 0x3D})
        self.assertEqual(dict(getters.field_callers(self.IMG, found)), {0x3D: [0x04]})

    def test_strings(self):
        self.assertIn((0x20, "hello world"), list(strings.find(self.IMG)))


if __name__ == "__main__":
    unittest.main()
