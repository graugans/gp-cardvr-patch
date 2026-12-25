"""spi_restore against a simulated NOR flash behind a simulated programmer."""
import contextlib
import hashlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
sys.path.insert(0, os.path.dirname(__file__))
import spi_restore
from test_spi_dump import Programmer

SIZE, SECTOR = 1 << 17, 4096
CHIP = b"\x5e\x40\x11"  # like the real one, but 128 KB


class Nor(Programmer):
    """Erase sets bits, program only clears them and wraps inside a page."""

    def __init__(self, flash, chip_id=CHIP, status=0, stuck=None, dies_after=None):
        self.status, self.stuck, self.dies_after = status, stuck, dies_after
        self.enabled, self.busy, self.changes = False, 0, []
        super().__init__(bytearray(flash), chip_id)

    def spi(self, out, n):
        op, pos = out[0], int.from_bytes(out[1:4], "big")
        if self.dies_after is not None and len(self.changes) >= self.dies_after:
            return b"\xff" * n
        if op == 0x05:
            self.opcodes.add(op)
            self.busy = max(0, self.busy - 1)
            return bytes([self.status | self.enabled << 1 | (self.busy > 0)])
        if self.busy:  # a real chip ignores everything else while busy
            return b"\xff" * n
        if op == 0x06:
            self.enabled = True
        elif op in (0x20, 0x02) and self.enabled:
            self.enabled, self.busy = False, 3
            self.changes.append((op, pos))
            if op == 0x20:
                pos -= pos % SECTOR
                self.flash[pos:pos + SECTOR] = b"\xff" * SECTOR
            else:
                for i, b in enumerate(out[4:]):
                    self.flash[pos - pos % 256 + (pos + i) % 256] &= b
            if self.stuck is not None:
                self.flash[self.stuck] &= 0xFE
        self.opcodes.add(op)
        return super().spi(out, n) if op in (0x9F, 0x03) else bytes(n)


def image():
    data = bytearray(b"".join(hashlib.sha256(bytes([i & 255, i >> 8])).digest() for i in range(SIZE // 32)))
    data[:4], data[0x10000:0x10009] = b"SPII", b"GPCODEROM"
    data[0x5100:0x5300] = b"\xff" * 0x200
    data[-2 * SECTOR:] = b"\xff" * 2 * SECTOR
    return bytes(data)


class SpiRestore(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.path = Path(d.name, "backup.bin")
        self.image = image()
        self.path.write_bytes(self.image)
        self.sum = hashlib.sha256(self.image).hexdigest()
        self.old = bytearray(self.image)
        self.old[0x5000:0x7000] = bytes(0x2000)
        self.old[0x12345] ^= 0x10

    def run_tool(self, chip, *args):
        out = io.StringIO()
        with mock.patch.object(sys, "argv", ["spi_restore", chip.port, *args]), \
                mock.patch.object(spi_restore, "KNOWN_CHIP", CHIP), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            try:
                spi_restore.main()
            except SystemExit as e:
                return f"{out.getvalue()}\nEXIT {e}"
        return out.getvalue()

    def write(self, chip):
        return self.run_tool(chip, str(self.path), "--write", "--sha256", self.sum)

    def saved(self):
        return list(self.path.parent.glob("*.replaced-*"))

    def test_dry_run_changes_nothing(self):
        chip = Nor(self.old)
        out = self.run_tool(chip, str(self.path))
        self.assertIn("3 of 32 sectors differ", out)
        self.assertIn("nothing written", out)
        self.assertEqual((chip.flash, chip.changes), (self.old, []))
        self.assertLessEqual(chip.opcodes, {0x9F, 0x05, 0x35, 0x15, 0x03})

    def test_restores_only_what_differs(self):
        chip = Nor(self.old)
        self.assertIn("RESTORE OK", self.write(chip))
        self.assertEqual(chip.flash, self.image)
        self.assertEqual([p for op, p in chip.changes if op == 0x20], [0x5000, 0x6000, 0x12000])
        self.assertEqual([p.read_bytes() for p in self.saved()], [bytes(self.old)])

    def test_same_image_writes_nothing(self):
        chip = Nor(self.image)
        self.assertIn("already holds", self.write(chip))
        self.assertEqual(chip.changes, [])

    def test_from_an_erased_chip(self):
        chip = Nor(b"\xff" * SIZE)
        self.assertIn("RESTORE OK", self.write(chip))
        self.assertEqual(chip.flash, self.image)

    def test_lost_contact_then_second_run(self):
        chip = Nor(self.old, dies_after=20)
        out = self.write(chip)
        self.assertIn("NOT DONE", out)
        self.assertNotIn("RESTORE OK", out)
        chip.dies_after, chip.busy = None, 0
        with mock.patch.object(spi_restore.time, "strftime", return_value="second"):
            self.assertIn("RESTORE OK", self.write(chip))
        self.assertEqual(chip.flash, self.image)

    def test_bad_cell_is_noticed(self):
        out = self.write(Nor(self.old, stuck=0x5000))
        self.assertIn("not empty after the erase", out)
        self.assertNotIn("RESTORE OK", out)

    def test_refusals(self):
        short = self.path.with_name("short.bin")
        short.write_bytes(self.image[:-SECTOR])
        junk = self.path.with_name("junk.bin")
        junk.write_bytes(bytes(SIZE))
        good = (str(self.path), "--write", "--sha256", self.sum)
        for expected, args, kw in (
                ("needs --sha256", (str(self.path), "--write"), {}),
                ("checksum of the image", (str(self.path), "--write", "--sha256", "00"), {}),
                ("image has", (str(short),), {}),
                ("not a dump of this camera", (str(junk),), {}),
                ("either an image or --test", (), {}),
                ("either an image or --test", (*good, "--test"), {}),
                ("write protection", good, {"status": 0x1C}),
                ("is not the", good, {"chip_id": b"\xef\x40\x11"}),
                ("reseat the clip", good, {"chip_id": b"\xff\xff\xff"})):
            with self.subTest(expected):
                chip = Nor(self.old, **kw)
                self.assertIn(expected, self.run_tool(chip, *args))
                self.assertEqual((chip.flash, chip.changes), (self.old, []))

    def test_test_mode_leaves_the_chip_as_it_was(self):
        chip = Nor(self.old)
        self.assertIn("TEST OK", self.run_tool(chip, "--test"))
        self.assertEqual(chip.flash, self.old)
        self.assertTrue(chip.changes)
        self.assertTrue(all(p >= SIZE - SECTOR for _, p in chip.changes))

    def test_test_mode_refuses_a_used_sector(self):
        self.old[-1] = 0
        chip = Nor(self.old)
        self.assertIn("not touching it", self.run_tool(chip, "--test"))
        self.assertEqual(chip.changes, [])

    def test_no_chip_erase_or_status_write(self):
        dev = spi_restore.Writer(Nor(self.old).port)
        for opcode in (0x01, 0x31, 0x11, 0x50, 0x52, 0xD8, 0xC7, 0x60):
            with self.assertRaises(ValueError):
                dev.spi(bytes([opcode]), 0)


if __name__ == "__main__":
    unittest.main()
