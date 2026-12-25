# RAW images: what the firmware can do

Can the Bauhn CWS 100 save RAW (Bayer) images? Not as shipped. The image
processor can write RAW frames to memory, and the firmware still contains
the driver code for it, but the camera never switches that path on. This
page collects what was found, so that a patch can build on it.

Nothing here has been tried on a camera. Everything comes from reading
`gp_cardvr_upgrade.bin` (SHA-256 `998915b6…71dfe9ac`); addresses refer to
the unpacked program (`app.bin` at address 0, see
[analysis.md](analysis.md)). Labels: **proven** = seen in the code,
**derived** = follows from the code plus the SDK of a sister chip,
**open** = not known yet.

## Short version

- Normal operation: sensor → MIPI → image processor (CDSP) → **YUV** into
  RAM → JPEG. No RAW frame is stored on the way. (proven)
- The CDSP has a RAW DMA output and a RAW input from RAM. The firmware has
  setters for both, and a branch that would send **RAW10** to RAM instead of
  YUV. A constant flag keeps that branch off. (proven)
- The sensor runs in a 2×2 binned mode, so a RAW frame would be
  2328×1748, not 16 MP. (proven, see [hardware.md](hardware.md))
- A RAW mode needs a patch of the program code, not only of resources.
  Before trying, back up the flash with a programmer and find the UART.

## The image processor's registers

The CDSP of the GPCV1167B sits at `0xD080_0000`. Its register layout matches
the CDSP of the GPL32900 (Linux SDK, `reg_cdsp.h`, base `0x9300_1000`
there). The firmware's register setters line up offset by offset with the
SDK's HAL functions (proven by comparing the code; `tools/regacc.py` lists
all accesses):

| Offset | SDK name | Setter in the firmware | Meaning |
|---|---|---|---|
| `+0x010` | raw data format | `0x82934` | Bayer order, 2 bits |
| `+0x0F4` | `cdspRgbSpMode` | `0x8376c` | RAW special mode |
| `+0x240` | `cdspDataFmt` | `0x82b00`, `0x82ab4` | bits 0–2 RAW path (0 = off, 1/3/5 = RGB path 1–3), bit 4 RAW8/RAW10, bit 5 YUV format |
| `+0x300` / `+0x304` | DMA YUV buffer A address / size | `0x82bb0` | |
| `+0x308` / `+0x30C` | DMA YUV buffer B address / size | `0x82bd4` | |
| `+0x310` | DMA RAW buffer address | `0x82c28` | |
| `+0x314` / `+0x318` | DMA RAW buffer size / line offset | `0x82bf8` (width, height, offset, bits per pixel 8 or 10) | |
| `+0x324` | DMA configuration | `0x82c64` | 0, 1, 2 → 3, 3 → 2 |

The SDK's comment calls bit 4 of `+0x240` "0: raw8, 1: raw10", but its own
format setter does the opposite (bit 4 set for RAW8). The firmware calls
the RAW path with bit 4 = 0 and sizes the buffer for 10 bits, which fits
"0 = RAW10". (derived)

## Where the frame goes today

The sensor and CDSP set-up is `0x53aec`, called once from `0x59f64` with the
frame buffer in `r1`. It reads the flag at `0x1AF408`:

- **Flag = 1** (`0x53dfc`): the buffer becomes DMA **YUV buffer A**
  (`0x82bb0`), DMA configuration 0. Later the RAW path is set to *off*
  (`0x82b00(0, 0, 1)` or `(0, 1, 1)`). This is what runs.
- **Flag ≠ 1** (`0x53c20`): the same buffer becomes the DMA **RAW buffer**
  (`0x82c28`), sized for RAW10 from the sensor's width and height
  (`0x82bf8(w, h, 0, 10)`), and the RAW path is switched on
  (`0x82b00(1, 0, 0)`, RGB path 1).

The flag is initialised to 1 in the data section and no code writes it
(proven: five reads at `0x51cec`, `0x53604`, `0x53698`, `0x536f8`,
`0x53c10`, no store).

During operation the frame-end callback `0x5943c` (registered by
`drv_l2_sensor_frame_range_clip`) sets YUV buffers A and B to one address
from its frame structure (`+0x18` width, `+0x1C` height, `+0x24` buffer).
How the shutter hands that buffer to the JPEG encoder has not been traced
yet. (open)

## Code that is there but never used

| What | Where | Status |
|---|---|---|
| Post-processing: CDSP reads a RAW frame **from RAM** and writes YUV (SDK: `gpCdspPostProcess`) | `0x51bcc`, CDSP command `0x30000000` in the dispatcher `0x51F8C` | proven present; no caller sends command `0x30000000` |
| Formats it accepts | `[fmt+4]`: 4 = YUV, 5–8 = RAW8, 9–12 = RAW10 (four Bayer orders each) | derived from the jump tables at `0x51bf4` and `0x53e3c` |
| Its input/output | struct of 0x1C bytes: `+0xC` width, `+0x10` height, `+0x14` RAW address, `+0x18` YUV address | proven |
| RAW capture mode variable ("CaptureRaw_Mode") | set at `0x54cd8` from the sensor configuration (`+0x28`) when the CDSP is enabled, stored at `0x200A64` | proven; nothing reads it |
| `drv_l2_capture_raw_set_cfg` with `MODE_PURERAW`, `MODE_LINCORR`, `MODE_LENSCMP`, `MODE_WBGAIN`, `MODE_LUTGAMMA` | only the strings at `0xEB094`–`0xEB180` | the function itself was not linked in; no code refers to these strings |

The mode names describe where the RAW data would be tapped: straight from
the sensor, after linearisation, after lens shading correction, after white
balance gain, after the gamma table.

## A possible way to a RAW mode

Untested ideas, roughly from easy to hard:

1. **See a RAW frame at all.** Patch the flag at `0x1AF408` to 0. The CDSP
   then writes RAW10 into the frame buffer instead of YUV. Preview and JPEG
   will show garbage, but with the UART console (115200 baud) and a small
   hook one could dump the buffer. Note: the flag lives in the packed
   program, so the patch means re-packing `GPZP`; the bootloader accepts any
   valid deflate stream, but this path has not been flashed yet.
2. **RAW on demand.** Hook one of the eight filters (or a value in
   `Setting.txt`): on that filter, switch the RAW path on for one frame
   (`0x82c28`, `0x82bf8`, `0x82b00(1, 0, 0)`), wait for the frame end,
   write `width × height × 10 / 8` bytes to the card with the firmware's
   own file functions (the same ones that read `timeset.txt`), switch
   back. Code goes into the free flash space (157 KB).
3. **RAW plus JPEG.** Keep the RAW frame and feed it through the unused
   post-processing (`0x30000000`) to get the YUV for the JPEG. That is what
   the SDK does for "capture from SDRAM".

On the computer: unpack RAW10 (four pixels in five bytes; on the Charmera
little-endian, see below, not the MIPI layout), pick the Bayer order the sensor table uses (value at
`ctx+0x824`, written to `+0x010`), and write a DNG. A short Python script
with `numpy` and a DNG writer is enough.

## It works on the Kodak Charmera

[charmera-raw](https://github.com/filmicgaze/charmera-raw) (MIT) saves a RAW
frame and a JPEG from the same exposure on a real Charmera, whose image
processor has the same register map. What its notes and source say, not
checked on the CWS 100:

- It uses the registers listed above: `+0x240` for the RAW path,
  `+0x310`–`+0x318` for the DMA buffer. It saves and restores them, plus
  `+0x018`, `+0x0D0`, `+0x180`, `+0x194`, `+0x208`, `+0x230`, `+0x300`,
  `+0x304` and `+0x600`.
- **Packing:** four samples in five bytes, read as one little-endian number:
  `s0 | s1 << 10 | s2 << 20 | s3 << 30`. MIPI RAW10 would keep the low bits
  in the fifth byte.
- **Black level:** `+0x018` subtracts a fixed value before the RAW output, so
  the white level drops (1023 − 16 = 1007 there).
- **White balance:** the gains in `+0xC0`–`+0xCC` (R, G, B, G) are stored with
  the frame and give the DNG its `AsShotNeutral`.
- The cache has to be invalidated before and after the DMA transfer, and the
  code waits for the frame end before it touches the buffer.

## What to expect

- 2328×1748 pixels, 10 bits, about 5 MB per frame.
- No JPEG artefacts, white balance and exposure can be set afterwards,
  somewhat more room in highlights and shadows. The sensor is tiny and the
  lens simple, so do not expect miracles.
- Full 16 MP would need a new register table for the IMX371 (no binning),
  and its datasheet is not public.

## Open points

- The capture path from the shutter to the JPEG encoder.
- The Bayer order of the IMX371 in this configuration, and whether the
  RAW10 packing is the same as on the Charmera.
- Whether the DMA can write a full RAW10 frame into the existing buffer
  (size of the buffer passed in `r1` at `0x59f64`).
- Board work first: flash backup with a programmer, UART pins.

## Sources

- charmera-raw: RAW capture on the Kodak Charmera, RF16 file format:
  https://github.com/filmicgaze/charmera-raw
- GPL32900 Linux SDK (wuxuefu/gpcv on GitHub): `reg_cdsp.h`, `hal_cdsp.c`,
  `gp_cdsp.c` for register names and the post-processing flow.
- [hardware.md](hardware.md): sensor mode, memory map, update path,
  recovery with a programmer.
