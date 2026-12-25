#!/usr/bin/env python3
"""Read an SPI NOR flash through a serprog programmer such as pico-serprog.

Sends read commands only (9F, 05, 35, 15, 03), never a write enable, write or
erase. Meant for chips that flashrom does not know. Python 3, Linux, no
extra packages.

    sudo python3 spi_dump.py /dev/ttyACM0 backup.bin
"""
import argparse
import hashlib
import os
import select
import struct
import sys
import termios
import time
import tty

ACK, NAK = 0x06, 0x15
READ_ONLY = {0x9F, 0x05, 0x35, 0x15, 0x03}  # ID, status registers, read data


class Serprog:
    allowed = READ_ONLY

    def __init__(self, port):
        self.fd = os.open(port, os.O_RDWR | os.O_NOCTTY)
        tty.setraw(self.fd)
        time.sleep(0.2)
        termios.tcflush(self.fd, termios.TCIOFLUSH)

    def recv(self, n, timeout=5):
        out = bytearray()
        while len(out) < n:
            if not select.select([self.fd], [], [], timeout)[0]:
                raise SystemExit(f"timeout: got {len(out)} of {n} bytes")
            part = os.read(self.fd, n - len(out))
            if not part:
                raise SystemExit("programmer is gone")
            out += part
        return bytes(out)

    def command(self, data, n=0):
        os.write(self.fd, data)
        if self.recv(1)[0] != ACK:
            raise SystemExit(f"programmer refused command {data[0]:#x}")
        return self.recv(n)

    def spi(self, out, n):
        if out[0] not in self.allowed:
            raise ValueError(f"command not allowed: {out[0]:#x}")
        head = b"\x13" + struct.pack("<I", len(out))[:3] + struct.pack("<I", n)[:3]
        return self.command(head + out, n)


def dump(dev, size, chunk=4096):
    data = bytearray()
    while len(data) < size:
        data += dev.spi(b"\x03" + struct.pack(">I", len(data))[1:], min(chunk, size - len(data)))
        if len(data) % 0x20000 == 0 or len(data) == size:
            print(f"\r  {len(data) * 100 // size:3d} %", end="", flush=True)
    print()
    return bytes(data)


def identify(dev, speed):
    """Set up the programmer, print what is connected, return (ID, size)."""
    dev.command(b"\x00")
    print("programmer:", dev.command(b"\x03", 16).rstrip(b"\0").decode("ascii", "replace"))
    dev.command(b"\x12\x08")
    speed = struct.unpack("<I", dev.command(b"\x14" + struct.pack("<I", speed), 4))[0]
    print(f"SPI clock:  {speed} Hz")
    ids = {dev.spi(b"\x9f", 3) for _ in range(20)}
    print("JEDEC ID:  ", ", ".join(sorted(i.hex(" ") for i in ids)))
    if len(ids) != 1 or ids & {b"\0\0\0", b"\xff\xff\xff"}:
        raise SystemExit("ID missing or unstable: reseat the clip")
    chip = ids.pop()
    print("status:    ", " ".join(dev.spi(bytes([c]), 1).hex() for c in (0x05, 0x35, 0x15)))
    if not 0x10 <= chip[2] <= 0x18:
        raise SystemExit(f"cannot tell the size from ID byte {chip[2]:#x}")
    size = 1 << chip[2]
    print(f"size:       {size} bytes")
    return chip, size


def read_twice(dev, size):
    print("first read")
    one = dump(dev, size)
    print("second read")
    two = dump(dev, size)
    if one != two:
        bad = [i for i in range(size) if one[i] != two[i]]
        raise SystemExit(f"reads differ in {len(bad)} bytes, first at {bad[0]:#x}: giving up")
    return one


def save_new(path, data):
    """Write a new file, owned by the user who called sudo."""
    with open(path, "xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    if "SUDO_UID" in os.environ:
        os.chown(path, int(os.environ["SUDO_UID"]), int(os.environ["SUDO_GID"]))


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("port")
    p.add_argument("output")
    p.add_argument("--speed", type=int, default=1_000_000, help="SPI clock in Hz (default 1 MHz)")
    p.add_argument("--id-only", action="store_true", help="only read the chip ID")
    a = p.parse_args()
    if os.path.exists(a.output):
        raise SystemExit(f"{a.output} exists, not overwriting it")

    dev = Serprog(a.port)
    chip, size = identify(dev, a.speed)
    if a.id_only:
        return

    one = read_twice(dev, size)
    if dev.spi(b"\x9f", 3) != chip:
        raise SystemExit("ID changed during the read: nothing saved")
    save_new(a.output, one)
    print("both reads are the same")
    print("SPII header:     ", "yes" if one[:4] == b"SPII" else "NO")
    print("GPCODEROM header:", "yes" if b"GPCODEROM" in one[0x10000:0x10020] else "NO")
    print("sha256:", hashlib.sha256(one).hexdigest())
    print("saved: ", a.output)


if __name__ == "__main__":
    sys.exit(main())
