"""spi_dump against a simulated serprog programmer on a pseudo terminal."""
import contextlib
import io
import os
import pty
import sys
import tempfile
import threading
import tty
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import spi_dump


class Programmer:
    def __init__(self, flash, chip_id, flaky=False):
        self.flash, self.chip_id, self.flaky = flash, chip_id, flaky
        self.opcodes, self.reads = set(), 0
        self.fd, self.slave = pty.openpty()
        tty.setraw(self.slave)
        self.port = os.ttyname(self.slave)
        threading.Thread(target=self.serve, daemon=True).start()

    def recv(self, n):
        out = b""
        while len(out) < n:
            out += os.read(self.fd, n - len(out))
        return out

    def spi(self, out, n):
        self.opcodes.add(out[0])
        if out[0] == 0x9F:
            return self.chip_id
        if out[0] == 0x03:
            self.reads += 1
            pos = int.from_bytes(out[1:4], "big")
            data = bytearray(self.flash[pos:pos + n])
            if self.flaky and self.reads == 20:
                data[5] ^= 1
            return bytes(data)
        return bytes(n)

    def serve(self):
        while True:
            c = self.recv(1)[0]
            answer = b""
            if c == 0x03:
                answer = b"simulated".ljust(16, b"\0")
            elif c == 0x12:
                self.recv(1)
            elif c == 0x14:
                answer = self.recv(4)
            elif c == 0x13:
                w, r = (int.from_bytes(self.recv(3), "little") for _ in range(2))
                answer = self.spi(self.recv(w), r)
            answer = b"\x06" + answer
            while answer:
                answer = answer[os.write(self.fd, answer):]


class SpiDump(unittest.TestCase):
    flash = b"SPII" + bytes(range(256)) * 255 + bytes(252)  # 64 KB

    def run_dump(self, programmer, name="out.bin"):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d, name)
            with mock.patch.object(sys, "argv", ["spi_dump", programmer.port, str(out)]), \
                    contextlib.redirect_stdout(io.StringIO()):
                try:
                    spi_dump.main()
                except SystemExit as e:
                    return str(e), out.exists()
            return out.read_bytes(), True

    def test_reads_flash_with_read_commands_only(self):
        p = Programmer(self.flash, b"\x5e\x40\x10")
        self.assertEqual(self.run_dump(p), (self.flash, True))
        self.assertLessEqual(p.opcodes, {0x9F, 0x05, 0x35, 0x15, 0x03})

    def test_no_contact(self):
        message, saved = self.run_dump(Programmer(self.flash, b"\xff\xff\xff"))
        self.assertIn("reseat the clip", message)
        self.assertFalse(saved)

    def test_differing_reads_are_not_saved(self):
        message, saved = self.run_dump(Programmer(self.flash, b"\x5e\x40\x10", flaky=True))
        self.assertIn("reads differ in 1 bytes", message)
        self.assertFalse(saved)

    def test_write_commands_are_refused(self):
        dev = spi_dump.Serprog(Programmer(self.flash, b"\x5e\x40\x10").port)
        for opcode in (0x06, 0x01, 0x02, 0x20, 0xD8, 0xC7):
            with self.assertRaises(ValueError):
                dev.spi(bytes([opcode]), 0)


if __name__ == "__main__":
    unittest.main()
