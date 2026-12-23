"""Tests with a small synthetic firmware: resource table, two WAVs, a JPEG."""
import hashlib
import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import gp_cardvr_patch as gp


def wav(samples, width=2):
    data = bytes([0x55]) * samples * width
    fmt = struct.pack("<HHIIHH", 1, 1, 16000, 16000 * width, width, 8 * width)
    body = b"WAVEfmt " + struct.pack("<I", 16) + fmt + b"data" + struct.pack("<I", len(data)) + data
    return b"RIFF" + struct.pack("<I", len(body)) + body


def jpeg(w, h, pad=0):
    sof = b"\xff\xc0" + struct.pack(">HBHHB", 11, 8, h, w, 1) + b"\x01\x11\x00"
    return b"\xff\xd8" + sof + b"\x00" * pad + b"\xff\xd9"


def firmware():
    d = bytearray(b"\xff" * (gp.RES_BASE + 8 * gp.SECTOR))
    d[gp.RES_BASE:gp.RES_BASE + gp.SECTOR] = b"GP.\0" + bytes(gp.SECTOR - 4)
    # sorted by name like the real table, but not by offset
    entries = [("BEEPWAV", 3, wav(50, 1)), ("CAPTUREWAV", 1, wav(100)),
               (gp.LOGO, 5, jpeg(160, 80, 10))]
    for i, (name, sector, blob) in enumerate(entries):
        e = gp.RES_BASE + 0x18 + i * gp.ENTRY
        d[e:e + 20] = name.encode().ljust(20, b"\0")
        d[e + 20:e + 24] = struct.pack("<I", sector)
        o = gp.RES_BASE + sector * gp.SECTOR
        d[o:o + len(blob)] = blob
    return d


class PatchTest(unittest.TestCase):
    def setUp(self):
        self.d = firmware()
        self.res = gp.resources(self.d)

    def test_resources(self):
        self.assertEqual([(n, s) for n, _, s in self.res],
                         [("BEEPWAV", 2 * gp.SECTOR), ("CAPTUREWAV", 2 * gp.SECTOR),
                          (gp.LOGO, 3 * gp.SECTOR)])

    def test_mute_keeps_capture_and_size(self):
        before = bytes(self.d)
        self.assertEqual(gp.mute(self.d, self.res, ["capture"]), ["BEEP"])
        self.assertEqual(len(self.d), len(before))
        cap = self.res[1][1]
        self.assertEqual(self.d[cap:cap + 2 * gp.SECTOR], before[cap:cap + 2 * gp.SECTOR])
        p, n, w = gp.wav_data(self.d, self.res[0][1])
        self.assertEqual((n, w), (50, 1))
        self.assertEqual(set(self.d[p:p + n]), {0x80})  # 8-bit silence

    def test_mute_unknown_name(self):
        with self.assertRaises(gp.FirmwareError):
            gp.mute(self.d, self.res, ["NOPE"])

    def test_logo(self):
        new = jpeg(160, 80, 3)
        self.assertEqual(gp.set_logo(self.d, self.res, new), (len(new), 3 * gp.SECTOR))
        off = self.res[2][1]
        self.assertEqual(bytes(self.d[off:off + len(new)]), new)

    def test_logo_wrong_size_or_too_big(self):
        with self.assertRaises(gp.FirmwareError):
            gp.set_logo(self.d, self.res, jpeg(320, 240))
        with self.assertRaises(gp.FirmwareError):
            gp.set_logo(self.d, self.res, jpeg(160, 80, 4 * gp.SECTOR))

    def test_unknown_firmware_needs_force(self):
        with tempfile.TemporaryDirectory() as t:
            fw, out = os.path.join(t, "fw.bin"), os.path.join(t, "out.bin")
            Path(fw).write_bytes(self.d)
            self.assertEqual(gp.main(["patch", fw, out, "--mute-except", "CAPTURE"]), 1)
            self.assertFalse(os.path.exists(out))
            self.assertEqual(gp.main(["patch", fw, out, "--mute-except", "CAPTURE", "--force"]), 0)
            self.assertNotEqual(hashlib.sha256(Path(out).read_bytes()).hexdigest(),
                                hashlib.sha256(self.d).hexdigest())


if __name__ == "__main__":
    unittest.main()
