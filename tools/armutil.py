"""Small helpers for reading 32-bit ARM (A32) firmware without symbols.

Everything here is plain Python. Only the disassembler (armdis.py) needs
capstone.
"""

import struct
import zlib


def u32(data, off):
    return struct.unpack_from("<I", data, off)[0]


def words(data, start=0, end=None):
    """Yield (offset, word) for every aligned 32-bit word."""
    end = len(data) - 3 if end is None else min(end, len(data) - 3)
    for off in range(start - start % 4, end, 4):
        yield off, u32(data, off)


def ldr_literal(off, word):
    """Address of the literal for `LDR Rd, [PC, #±imm]`, else None.

    In ARM state PC reads as the instruction address + 8.
    """
    if word & 0x0F7F0000 != 0x051F0000:
        return None
    imm = word & 0xFFF
    return off + 8 + (imm if word & (1 << 23) else -imm)


def branch_target(off, word):
    """(target, is_link) for B/BL, else None. BLX (cond 0xF) is skipped."""
    if word >> 28 == 0xF or (word >> 25) & 0x7 != 0b101:
        return None
    imm = word & 0xFFFFFF
    if imm & 0x800000:
        imm -= 0x1000000
    return off + 8 + imm * 4, bool(word & (1 << 24))


def ldr_uses(data, start=0, end=None):
    """Yield (offset, literal_address, value) for every PC-relative LDR."""
    for off, w in words(data, start, end):
        lit = ldr_literal(off, w)
        if lit is not None and 0 <= lit <= len(data) - 4:
            yield off, lit, u32(data, lit)


def cstring(data, addr, minlen=3, maxlen=120):
    """Printable NUL-terminated string at addr, else None."""
    if not 0 <= addr < len(data):
        return None
    end = data.find(b"\0", addr, addr + maxlen + 1)
    if end < 0:
        return None
    s = data[addr:end]
    if len(s) < minlen or not all(32 <= c < 127 or c in (9, 10, 13) for c in s):
        return None
    return s.decode("ascii")


def gpzp_app(fw, header_off=0x10000):
    """Unpack the program from a GPCODEROM header + GPZP raw deflate stream.

    Header fields (sectors of 512 bytes, relative to the header): start
    sector at +0x17, end sector at +0x2E. Returns (app_bytes, stream_start,
    stream_end).
    """
    if fw[header_off + 4:header_off + 13] != b"GPCODEROM":
        raise ValueError(f"no GPCODEROM header at {header_off:#x}")
    start = header_off + 512 * struct.unpack_from("<I", fw, header_off + 0x17)[0]
    if fw[start:start + 4] != b"GPZP":
        raise ValueError(f"no GPZP block at {start:#x}")
    d = zlib.decompressobj(-15)
    app = d.decompress(fw[start + 4:]) + d.flush()
    end = len(fw) - len(d.unused_data)
    return app, start, end
