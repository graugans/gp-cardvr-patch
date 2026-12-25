#!/usr/bin/env python3
"""Write a backup made with spi_dump.py back to the SPI NOR flash.

Without --write it only compares and shows what it would change. With --write
it rewrites the 4 KB sectors that differ, checks each one, then reads the whole
chip again. The old contents are saved to a new file first. --test tries erase
and write on the last sector only, and only if that sector is empty.

    sudo python3 spi_restore.py /dev/ttyACM0 --test
    sudo python3 spi_restore.py /dev/ttyACM0 backup.bin
    sudo python3 spi_restore.py /dev/ttyACM0 backup.bin --write --sha256 <checksum>

Needs a serprog programmer such as pico-serprog. Python 3, Linux.
"""
import argparse
import hashlib
import struct
import sys
import time

import spi_dump

SECTOR, PAGE = 4096, 256
WIP, WEL = 0x01, 0x02  # status register 1: busy, write enabled
KNOWN_CHIP = b"\x5e\x40\x15"  # T25S16


class Writer(spi_dump.Serprog):
    # plus: write enable, page program, 4 KB sector erase. No chip erase, no
    # writes to the status registers.
    allowed = spi_dump.READ_ONLY | {0x06, 0x02, 0x20}

    def read(self, pos, n):
        return self.spi(b"\x03" + struct.pack(">I", pos)[1:], n)

    def modify(self, opcode, pos, data=b""):
        self.spi(b"\x06", 0)
        status = self.spi(b"\x05", 1)[0]
        if status & (WEL | WIP) != WEL or status == 0xFF:
            raise SystemExit(f"chip does not accept writes at {pos:#x} (status {status:#04x})")
        self.spi(bytes([opcode]) + struct.pack(">I", pos)[1:] + data, 0)
        end = time.monotonic() + 5
        while self.spi(b"\x05", 1)[0] & WIP:
            if time.monotonic() > end:
                raise SystemExit(f"chip stays busy at {pos:#x}")

    def write_sector(self, pos, data):
        if pos % SECTOR or len(data) != SECTOR:
            raise ValueError("not a whole sector")
        self.modify(0x20, pos)
        if self.read(pos, SECTOR) != b"\xff" * SECTOR:
            raise SystemExit(f"sector {pos:#x} is not empty after the erase")
        for i in range(0, SECTOR, PAGE):
            page = data[i:i + PAGE]
            if page != b"\xff" * PAGE:
                self.modify(0x02, pos + i, page)
        if self.read(pos, SECTOR) != data:
            raise SystemExit(f"sector {pos:#x} reads back wrong")


def check_writable(dev, chip):
    if chip != KNOWN_CHIP:
        raise SystemExit(f"chip {chip.hex(' ')} is not the {KNOWN_CHIP.hex(' ')} this was made for")
    one, two = (dev.spi(bytes([c]), 1)[0] for c in (0x05, 0x35))
    if one & 0xFC or two & 0x41:  # protection bits, or their meaning inverted/locked
        raise SystemExit(f"write protection is set (status {one:#04x} {two:#04x}): not touching it")


def test_sector(dev, size):
    pos = size - SECTOR
    empty = b"\xff" * SECTOR
    if dev.read(pos, SECTOR) != empty or dev.read(pos, SECTOR) != empty:
        raise SystemExit(f"last sector {pos:#x} is not empty: not touching it")
    neighbour = dev.read(pos - SECTOR, SECTOR)
    pattern = b"".join(hashlib.sha256(struct.pack(">I", i)).digest() for i in range(SECTOR // 32))
    dev.write_sector(pos, pattern)
    print(f"wrote a pattern to {pos:#x} and read it back")
    dev.write_sector(pos, empty)
    print("erased it again")
    if dev.read(pos - SECTOR, SECTOR) != neighbour:
        raise SystemExit(f"the sector before it ({pos - SECTOR:#x}) changed: do not write anything else")
    print("TEST OK: erase and write work, the sector is empty again")


def ranges(sectors):
    out = []
    for s in sectors:
        if out and out[-1][1] == s:
            out[-1][1] = s + SECTOR
        else:
            out.append([s, s + SECTOR])
    return out


def load_image(path, checksum):
    with open(path, "rb") as f:
        image = f.read()
    digest = hashlib.sha256(image).hexdigest()
    print("image sha256:", digest)
    if checksum and checksum.lower() != digest:
        raise SystemExit("checksum of the image does not match")
    if image[:4] != b"SPII" or b"GPCODEROM" not in image[0x10000:0x10020]:
        raise SystemExit("image is not a dump of this camera (SPII / GPCODEROM missing)")
    return image


def restore(dev, chip, size, image, path, write):
    if len(image) != size:
        raise SystemExit(f"image has {len(image)} bytes, the chip {size}")
    old = spi_dump.read_twice(dev, size)
    todo = [s for s in range(0, size, SECTOR) if old[s:s + SECTOR] != image[s:s + SECTOR]]
    print(f"{len(todo)} of {size // SECTOR} sectors differ")
    for a, b in ranges(todo):
        print(f"  {a:#08x} - {b - 1:#08x}")
    if not todo:
        print("the chip already holds this image")
        return
    if not write:
        print("nothing written (that takes --write)")
        return

    saved = f"{path}.replaced-{time.strftime('%Y%m%d-%H%M%S')}"
    spi_dump.save_new(saved, old)
    print("old contents saved:", saved)
    try:
        for n, s in enumerate(todo, 1):
            if dev.spi(b"\x9f", 3) != chip:
                raise SystemExit(f"lost contact to the chip before sector {s:#x}")
            dev.write_sector(s, image[s:s + SECTOR])
            print(f"\r  {n} of {len(todo)} sectors", end="", flush=True)
        print("\nchecking the whole chip")
        if spi_dump.dump(dev, size) != image:
            raise SystemExit("the chip differs from the image")
    except (SystemExit, KeyboardInterrupt) as e:
        print()
        raise SystemExit(f"NOT DONE: {str(e) or 'interrupted'}\n"
                         "The flash may be half written, do not start the camera. Check the clip and\n"
                         "run the same command again: it goes on with the sectors that still differ.")
    print("RESTORE OK: the chip holds exactly this image")


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("port")
    p.add_argument("image", nargs="?")
    p.add_argument("--write", action="store_true", help="really write (needs --sha256)")
    p.add_argument("--sha256", help="expected checksum of the image")
    p.add_argument("--test", action="store_true", help="try erase and write on the empty last sector")
    p.add_argument("--speed", type=int, default=1_000_000, help="SPI clock in Hz (default 1 MHz)")
    a = p.parse_args()
    if a.test == bool(a.image) or (a.test and a.write):
        p.error("give either an image or --test")
    if a.write and not a.sha256:
        p.error("--write needs --sha256 with the checksum noted at backup time")

    image = load_image(a.image, a.sha256) if a.image else None
    dev = Writer(a.port)
    chip, size = spi_dump.identify(dev, a.speed)
    check_writable(dev, chip)
    if a.test:
        test_sector(dev, size)
    else:
        restore(dev, chip, size, image, a.image, a.write)


if __name__ == "__main__":
    sys.exit(main())
