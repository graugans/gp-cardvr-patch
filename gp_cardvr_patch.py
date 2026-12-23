#!/usr/bin/env python3
"""Swap sounds and the start screen in a Generalplus gp_cardvr_upgrade.bin.

Many cheap cameras and dashcams with a Generalplus chip are updated by
putting gp_cardvr_upgrade.bin on the memory card. Next to the program code
the file holds a resource region with WAV sounds and JPEG images. This tool
only rewrites resources in place: sizes and offsets stay the same, the
program code is never touched.

  gp_cardvr_patch.py list FIRMWARE
  gp_cardvr_patch.py patch FIRMWARE OUT [--mute-except NAME ...]
                     [--logo FILE.jpg | --logo-text TEXT] [--force]

Use at your own risk: a failed firmware update can brick the device.
"""
import argparse
import hashlib
import io
import struct
import sys
from pathlib import Path

# Firmware files this tool was tested with (SHA-256 of the unmodified file).
KNOWN = {
    "998915b6a94af42fc07514e94131d0f3c424ebdd66ba11f00dc4e61f71dfe9ac":
        "Bauhn CWS 100 (Aldi 862085), EF205C_1167_SVN2566_JD9850_160x80_371_"
        "20261010__HELLO_48M",
}

RES_BASE = 0xE0000  # resource region in the files seen so far
SECTOR = 512
ENTRY = 24          # 20 bytes name (type suffix glued on), 4 bytes sector
LOGO = "POWER_ON_LOGOJPG"


class FirmwareError(Exception):
    pass


def resources(d, base=RES_BASE):
    """Return [(name, offset, slot size)] from the resource table."""
    if d[base:base + 4] != b"GP.\0":
        raise FirmwareError(f"no resource table at {base:#x}")
    items = []
    for i in range(256):
        e = d[base + 0x18 + i * ENTRY:base + 0x18 + (i + 1) * ENTRY]
        raw = e[:20].split(b"\0")[0]
        if not raw or not all(0x20 < c < 0x7F for c in raw):
            break
        off = base + struct.unpack("<I", e[20:24])[0] * SECTOR
        if off > len(d):  # an empty last resource may sit right at the end
            raise FirmwareError(f"{raw.decode()} points behind the end of the file")
        items.append((raw.decode(), off))
    if not items:
        raise FirmwareError("empty resource table")
    # The table is sorted by name, not by offset: a slot ends where the
    # next resource (by offset) starts.
    offsets = sorted({o for _, o in items}) + [len(d)]
    return [(n, o, offsets[offsets.index(o) + 1] - o) for n, o in items]


def wav_data(d, off):
    """Return (data offset, data length, bytes per sample) of a PCM WAV."""
    if d[off:off + 4] != b"RIFF" or d[off + 8:off + 16] != b"WAVEfmt ":
        raise FirmwareError(f"no WAV at {off:#x}")
    fmt, _ch, _rate, _br, _ba, bits = struct.unpack("<HHIIHH", d[off + 20:off + 36])
    if fmt != 1:
        raise FirmwareError(f"WAV at {off:#x} is not PCM")
    p = off + 12
    while d[p:p + 4] != b"data":
        p += 8 + struct.unpack("<I", d[p + 4:p + 8])[0]
        if p >= off + 4096:
            raise FirmwareError(f"no data chunk in WAV at {off:#x}")
    return p + 8, struct.unpack("<I", d[p + 4:p + 8])[0], bits // 8


def mute(d, res, keep):
    keep = {k.upper().removesuffix("WAV") + "WAV" for k in keep}
    unknown = keep - {n for n, _, _ in res}
    if unknown:
        raise FirmwareError(f"unknown sound(s): {', '.join(sorted(unknown))}")
    muted = []
    for name, off, _ in res:
        if name.endswith("WAV") and name not in keep:
            p, n, width = wav_data(d, off)
            d[p:p + n] = (b"\x80" if width == 1 else b"\0") * n
            muted.append(name[:-3])
    return muted


def text_logo(text, size=(160, 80)):
    """Render white text on black as JPEG (needs Pillow)."""
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new("RGB", size, "black")
    draw = ImageDraw.Draw(im)
    font = ImageFont.load_default(size=32)
    draw.text((size[0] // 2, size[1] // 2), text, font=font, fill="white", anchor="mm")
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=80, subsampling=2)
    return buf.getvalue()


def jpeg_size(jpg):
    """Return (width, height) from the SOF marker of a baseline JPEG."""
    p = 2
    while p < len(jpg) - 9:
        if jpg[p] != 0xFF:
            raise FirmwareError("broken JPEG")
        marker, length = jpg[p + 1], struct.unpack(">H", jpg[p + 2:p + 4])[0]
        if marker in (0xC0, 0xC1):
            h, w = struct.unpack(">HH", jpg[p + 5:p + 9])
            return w, h
        if marker == 0xC2:
            raise FirmwareError("progressive JPEG, use baseline")
        p += 2 + length
    raise FirmwareError("no frame header in JPEG")


def set_logo(d, res, jpg):
    slots = {n: (o, s) for n, o, s in res}
    if LOGO not in slots:
        raise FirmwareError("no start screen in this firmware")
    off, slot = slots[LOGO]
    end = d.find(b"\xff\xd9", off) + 2
    if jpeg_size(jpg) != jpeg_size(bytes(d[off:end])):
        raise FirmwareError(f"logo must be {jpeg_size(bytes(d[off:end]))} pixels")
    if not jpg.startswith(b"\xff\xd8") or len(jpg) > slot:
        raise FirmwareError(f"logo must be a JPEG of at most {slot} bytes, is {len(jpg)}")
    d[off:off + slot] = jpg + b"\xff" * (slot - len(jpg))
    return len(jpg), slot


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    ls = sub.add_parser("list", help="show the resources")
    ls.add_argument("firmware")
    pa = sub.add_parser("patch", help="write a patched copy")
    pa.add_argument("firmware")
    pa.add_argument("out")
    pa.add_argument("--mute-except", nargs="*", metavar="NAME",
                    help="silence every sound except these (e.g. CAPTURE)")
    lg = pa.add_mutually_exclusive_group()
    lg.add_argument("--logo", help="JPEG for the start screen")
    lg.add_argument("--logo-text", help="render this text as start screen (Pillow)")
    pa.add_argument("--force", action="store_true",
                    help="allow firmware this tool was not tested with")
    a = ap.parse_args(argv)

    d = bytearray(Path(a.firmware).read_bytes())
    digest = hashlib.sha256(d).hexdigest()
    try:
        res = resources(d)
        if a.cmd == "list":
            print(f"# {KNOWN.get(digest, 'unknown firmware')}")
            for name, off, size in res:
                print(f"{name:24s} {off:#9x} {size:8d}")
            return 0
        if digest not in KNOWN and not a.force:
            raise FirmwareError("unknown firmware (not in KNOWN); --force at your own risk")
        if a.mute_except is None and not (a.logo or a.logo_text):
            raise FirmwareError("nothing to do: give --mute-except and/or --logo")
        if a.mute_except is not None:
            print("muted:", " ".join(mute(d, res, a.mute_except)) or "-")
        if a.logo or a.logo_text:
            jpg = Path(a.logo).read_bytes() if a.logo else text_logo(a.logo_text)
            used, slot = set_logo(d, res, jpg)
            print(f"logo: {used} of {slot} bytes")
    except FirmwareError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    Path(a.out).write_bytes(d)
    print(f"written {a.out} (sha256 {hashlib.sha256(d).hexdigest()})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
