# Bauhn CWS 100: hardware read from the firmware

Datasheet of the retro camera sold by Aldi (art. 862085). [Main board](#main-board)
is read from photos of our own opened camera; the flash chip has also been
read out. Everything else comes from the manufacturer's firmware
update (`FW-Update_CWS100_8MP-48MP.zip`, version
`EF205C_1167_SVN2566_JD9850_160x80_371_20261010__HELLO_48M`) and from the chip
vendor's product page. Every statement carries a confidence:

- **proven**: in the code, a debug string or a register table
- **derived**: concluded from addresses, sizes or calls
- **vendor**: Generalplus product page, not checked on the camera
- **photo**: visible in photos of the opened camera
- **open**: not known yet

If you open the camera, please check the parts on the board against this.
How the findings were made is described in [analysis.md](analysis.md).

## Manufacturer

**EFAN Tech (Shenzhen)**, a B2B maker of dashcams and digital cameras that
sells the same device to retailers with different resolution claims (hint
from a Reddit post). The main board is labelled `EF205C-MAIN`, the firmware
name starts with `EF205C`, and EFAN lists an
["EF205 Retro Digital Camera"](https://www.efancam.com/product/11.html) with
0.96" screen, 8 to 48 MP and a detachable 800 mAh battery. That EF205C is a
variant of the EF205 is derived. The rest (`1167`, `JD9850_160x80`, `371`, `48M`)
names chip, display, sensor and advertised resolution; other variants likely
get their own firmware with a different name.

## Main board

Read from photos of our own camera, and compared with the earlier teardown in
[ttoopp/cws100](https://github.com/ttoopp/cws100). Both cameras have the same
board revision. Types marked "derived" are concluded from the marking and the
surrounding parts, not from a datasheet match or a measurement.

![Main board, side facing the lens, shield can removed](img/cws100-board-soc-side.jpg)

| Part | What the photos show | Status |
|---|---|---|
| Board | `EF205C-MAIN-V03-20260327`: revision 3, 27 March 2026 | photo |
| SoC | QFN under the shield can, no type name. Ours: `16B` / `MGYPQ5` / `2615`, ttoopp's: `16B` / `MGCA5F` / `2604`. So line 2 looks like a lot code and line 3 like a date code (week 15 and week 4 of 2026) | photo, meaning derived |
| Flash | SOP-8 under the same shield can, marked `T25S16` / `PETSKB` / `P4T156`: 16 Mbit SPI NOR, JEDEC ID `5E 40 15`, see [below](#spi-nor-flash-layout-of-the-update-file) | photo, ID proven, type derived |
| Crystal | 32.768 kHz next to the SoC, for the RTC | photo, purpose derived |
| Regulators | four SOT-23-5 under the shield can, marked `1928`, `1912`, `1918`, `1928`; probably 2.8 V, 1.2 V, 1.8 V and 2.8 V | photo, voltages derived |
| Audio amplifier | 8-pin MSOP marked `4890` / `6021`, probably an LM4890 type | photo, type derived |
| Charger | SOP-8 on the display side, marking ends in `4056D`: a linear single-cell Li-ion charger of the 4056 type | photo, type derived |
| Converters | two 5-pin parts with an inductor each, on the display side | photo, purpose derived |
| LEDs | two, side by side at the board edge next to USB, each with its own series resistor; see [Status LED](#status-led) | photo |
| Test pad `TX` | round copper pad at the board edge, between the LEDs and the label `TX`; see [Serial console](#serial-console-uart). No `RX` label found | photo; no serial output seen, probably shared with the status LED |
| Reset | unpopulated footprint `RESET` at the same edge, on the other side of USB | photo |
| Microphone | footprint `MIC`, unpopulated | photo |
| Key board | separate board `EF205C-KEY-V02 2026-02-28` with `SHUTTER` and `POWER`, ribbon cable to the connector `TO KEY` | photo |
| Battery | three spring contacts | photo |

![Main board, display side](img/cws100-board-display-side.jpg)

How to open the camera, with photos: [disassembly.md](disassembly.md). SoC,
flash, LEDs and the `TX` pad are on the side facing the lens, so the board has to come out to
reach them. The shield can over SoC and flash is clipped on and glued.

## Block diagram

![Block diagram](img/block-diagram.svg)

Source: [img/block-diagram.dot](img/block-diagram.dot) (Graphviz,
`dot -Tsvg block-diagram.dot -o block-diagram.svg`).

## Processor (SoC)

| | | |
|---|---|---|
| Chip | Generalplus **GPCV1167B** | derived: "1167" in the firmware name, every feature below matches |
| CPU | ARM926EJ-S (ARMv5TEJ), code in ARM state | proven: vector table, instruction set; core per vendor |
| Clock | up to 513 MHz CPU / 171 MHz system | vendor; the actual clock is not visible |
| Cache, TCM | 16 KB I/D cache, 64 KB TCM | vendor |
| Internal SRAM | up to 220 KB at `0xF800_0000` | size vendor, address proven (bootloader runs there) |
| DRAM | 16 MB (128 Mbit) DDR in the chip package (SIP) | vendor, matches the heap end at `0xFB_DFFF` |
| Package | QFN64 | vendor |
| OS | FreeRTOS | proven: `pvPortMalloc`, `traceMALLOC` |
| SDK | Generalplus SDK, layers `drv_l1_*` (registers), `drv_l2_*` (drivers), `gplib` | proven |
| Build | 2026-10-10 09:58, SVN 2566 | proven |

Limits of the chip you can see on the camera:

- The image processor handles raw data up to **5 MP** (vendor). That is why
  the firmware reads the 16 MP sensor with 2×2 binning (2328×1748, 4 MP).
- The JPEG codec goes up to 64 MP. The "48 MP" are an upscaled 4 MP image
  that the codec can just about store.

## Memory

### No EEPROM

There is no separate chip for settings. The camera stores them on power-off
with a checksum in the **SPI NOR flash**, next to the firmware (proven:
store routine with CRC, reading from "NVRAM" = flash). There is no EEPROM
driver in the code.

### SPI NOR flash (layout of the update file)

The chip is marked `T25S16` (photo). Going by the name it holds 16 Mbit = 2 MB,
which fits the update file of 1,934,336 bytes (`0x1D_8400`). A distributor
lists a [T25S16](http://www.fs-rank.com/pages/products.html) with 2048K × 8,
2.7 to 3.6 V and up to 108 MHz, and there is a
[BrightMoon datasheet](https://en.sekorm.com/doc/1343955.html) for a 16 Mbit
part of that name. That our chip is this part is derived. Its JEDEC ID, read
from the chip, is **`5E 40 15`** (proven); `15` stands for 2 MB. flashrom's
list assigns `5E` to Zbit Semiconductor, among others, so the maker stays open.

A dump of the whole chip ([flash-dump.md](flash-dump.md)) shows that the update
file is stored unchanged from offset 0: the first 1,934,336 bytes equal the
installed file.

![Flash layout](img/flash-layout.svg)

| Offset | Size | Content |
|---|---|---|
| `0x00_0000` | 512 B | `SPII` header: load address, size, then register init values (`SRIy`, DDR and clocks among them) |
| `0x00_0200` | 56 KB | second-stage bootloader, runs in internal SRAM |
| `0x01_0000` | 512 B | `GPCODEROM` header |
| `0x01_0200` | 675 KB | program, `GPZP` + raw deflate, unpacks to 1,780,208 B |
| `0x0B_8C5C` | 157 KB | free |
| `0x0E_0000` | 993 KB | resources: table `GP.\0`, 20 sounds (WAV), images (JPEG, GPZP), `GPRS.PAK` with strings and factory settings |

#### Settings log behind the firmware

Read from the dump of one camera:

- The settings are at `0x1E_0000`, in records of **512 bytes**. The camera
  appends a new one instead of overwriting; ours held 42 records up to
  `0x1E_53FF`. Everything else behind the update file is empty (`FF`).
- Only these bytes differ between the records:

| Offset | Values seen | Meaning |
|---|---|---|
| `0x10` | 0 to 3 | photo size: 0 = 48 MP, 1 = 20, 2 = 12, 3 = 8; the code also has 4 = 5 MP and 5 = 3 MP |
| `0x1B` | 0, 1, 2 | flash OFF / ON / AUTO, same offset as in the settings struct |
| `0x3D` | 0 to 7 | probably the selected filter (derived). In a second dump after more use, 7 of 8 new records changed it |
| `0x90`–`0x93` | | probably the checksum (derived): same settings, same value |

What happens when the log area is full is open.

Boot has three stages (proven by the debug strings):

1. **Boot ROM** in the chip (`0xFFFF_0000`) reads the `SPII` header, applies
   the register table (DDR, clocks) and loads the bootloader into SRAM
   ("Romcode load BL time").
2. **Bootloader** finds `GPCODEROM`, unpacks the program into DDR at
   address 0 and jumps there ("BOOT LOADER EXIT, Target_Addr").
3. **Program**: start-up code copies data, clears BSS, sets the stacks and
   calls `main`, which sets up the heap and starts FreeRTOS.

### Firmware update

The update is run by **the program itself**, not by the boot ROM or the
bootloader. The bootloader has no SD driver, it only reads the SPI flash
(proven).

1. When the card is mounted, the program looks for `G:\gp_cardvr_upgrade.bin`
   (or `gp_cardvr_upgrade_no_del.bin`, which is not deleted afterwards).
2. It stops all but a few tasks, reads the file in 64 KB chunks and writes it
   **from flash offset 0**, including the `SPII` header and the bootloader:
   erase block (up to 20 tries), program 256-byte pages, read back and
   compare (up to 5 tries).
3. It deletes the file and shows "Upgrade OK" or "Upgrade Fail".
4. After a successful update the camera **switches itself off** (seen on the
   camera). That is normal: switch it on again with ON/OFF.

The only check is the read-back. Neither the update nor the bootloader
checks model, version or a checksum of the file (proven: no comparison in
the update code). The packed program is followed by the CRC-32 and the length
of the unpacked one (8 bytes), but the bootloader does not compare them. It
only unpacks deflate blocks with **fixed Huffman tables** (proven by running
its unpacker in an emulator), so a repacked program must use `Z_FIXED`, as
`tools/cws100_bw_filter.py` does. The `GPCODEROM` header
holds only the start and end sector of the packed program (512-byte sectors
from `0x1_0000`: `+0x17` = 1, `+0x2E` = 1351, matching the file). Another project has flashed
modified programs with its own code on the same chip
(GPCV11_Patch_and_Flash_OTA, see sources), which confirms the missing check.
Consequences:

- A program that crashes before the card is mounted cannot replace itself.
  Then only a programmer on the flash chip helps (open the camera), or a USB
  boot mode of the boot ROM, if there is one. The firmware says nothing
  about that.
- Power loss during the update destroys the bootloader, because block 0 is
  written first. Charge the battery before updating.
- There is also an update path over Wi-Fi from the template, unreachable on
  this camera.

![Boot and update flow](img/boot-update.svg)

### CPU memory map

| Address | Content | Confidence |
|---|---|---|
| `0x0000_0000` – `0x0010_43DF` | code and constants (1.0 MB), vector table at 0 | proven |
| `0x0010_43E0` – `0x001B_29EF` | initialised data (0.7 MB) | proven |
| `0x001B_4000` – `0x0027_33E7` | BSS (0.75 MB), settings struct at `0x0020_E508` | proven |
| after that | stacks of the CPU modes (4 KB and 8 KB each) | proven |
| ~`0x0027_A000` – `0x00FB_DFFF` | heap (~13 MB): frame buffers, JPEG, audio | proven |
| `0x00FC_0000` – `0x00FF_FFFF` | 256 KB at the top of DDR, not in the heap | derived, purpose unknown |
| `0xC000_0000` – `0xC02F_FFFF` | peripherals (system control, UART, audio, timers, MIPI, …) | derived |
| `0xD000_0000` – `0xD1FF_FFFF` | bus peripherals, among them `0xD080_0000` image processor, `0xD0F0_0000` MIPI receiver, `0xD110_0000` SD, `0xD150_0000` H.264 | derived from driver accesses |
| `0xF800_0000` | internal SRAM | proven |
| `0xFFFF_0000` | boot ROM, high vectors | derived |

## Image sensor

| | | |
|---|---|---|
| Sensor | Sony **IMX371**, 16 MP (4656×3496), 1.0 µm pixels | proven (`IMX371_cdsp_mipi_init`), data from Sony |
| Interface | MIPI CSI-2, 2 lanes, RAW10, 30 fps | proven ("IMX371 2Lane 30fps") |
| Control | SCCB (I²C) | proven ("sccb write fail") |
| Mode | a single register table: full array, 2×2 binning, output 2328×1748 | proven |
| Focus | fixed, minimum distance about 50 cm | manufacturer's manual |

## Image processor and filters

The image processor ("CDSP") starts at `0xD080_0000`. Every filter calls the
same function (`0x555E4`, command `0x30000015`; a second parameter set via
`0x55660`, command `0x30000016`) with four numbers. They end up in the unit
that the Generalplus Linux SDK calls `YbYcSatHue`. The test photos (below)
show: colour cast in Cb and Cr, saturation, hue.

| Value | Register | Meaning | Confidence |
|---|---|---|---|
| A, signed | `+0x0C` bits 8–15 | colour cast Cb (blue/yellow) | measured on test photos |
| B, signed | `+0x0C` bits 16–23 | colour cast Cr (red/green) | measured on test photos |
| C = D | `+0x14` bits 8–23 | saturation U and V, 32 = 1.0 | proven (black and white sets both to 0) |
| fixed 0/64 | `+0x14C`, `+0x150` | hue as sine/cosine, neutral | proven |
| fixed | `+0x154` bit 4 | unit enable | proven |

"std" is the default the camera loads at run time. Each filter also sets:

| What | How | Confidence |
|---|---|---|
| Warmth x | `0x559A0(x)`, command `0x3000002F`. The white balance task (`gp_awb_process`, `0x4FB64`) multiplies the red gain by x/64 and the blue gain by 64/x; they end up in `+0xC0` (R) and `+0xC8` (B). 64 = neutral, above = warmer | proven |
| Tone curve | pointer at `ctx+0x179C`: 256 bytes, input to output, written to the table memory at `+0x800` (block `0x0E0E`) by `0x84B24`; `+0x14` bit 7 is set afterwards | table proven; that it acts on brightness only is derived |
| Colour matrix | pointer at `ctx+0x1794`: nine 16-bit values, loaded by `0x552B0` (command `0x3000000E`) into `+0x11C`–`+0x12C` | proven |

| Filter | A | B | Saturation | Warmth x | Curve, matrix |
|---|---|---|---|---|---|
| Black and White | std | std | 0 | std | |
| Retro | −8 | +2 | 45 | 90 | curve `0xEB520` (same as Gothic) |
| Dog Eye | +25 | −5 | std + 10 | 80 | |
| Sunset | std − 18 | std + 22 | std + 40 | 70 | |
| Beauty | variable | 0 | std + 30 | std | curve `0xEB320` |
| Gothic Style | +5 | −2 | 12 | 50 | curve `0xEB520`, matrix `0xEB620` |
| Soft | −18 | +12 | 35 | 70 | |

The code has 22 effect functions, all behind the same dispatcher
(`0x31B18`) as the seven above. According to the manual the FILTER key
reaches eight effects (Standard plus these seven); the rest are template
leftovers. Among them (A, B, saturation): black and white with −10/+10/0
(a sepia, going by the measurement below), one with −20/+20/10, one with −30/−30, one with saturation 96 (3×), one with
std − 36/std + 36. Per the Linux SDK the image processor of this family can
also do negative, binarize, emboss, solarize and sepia; not checked on this
chip. Read them with `tools/cws100_filters.py`.

### Measured on test photos

![All eight filters on the same subject](img/cws100-filters.jpg)

Five series of eight photos each, in the order of the FILTER key. Every
photo was aligned to the Standard photo of its series and compared block by
block in YCbCr. The colour cast is the shift at neutral grey (mean of four
series; in the fifth the framing moves too much). Saturation comes from the
best aligned series, relative to Standard. "Saturation, code" is C divided by
a default of 50.

| Filter | A / B in the code | Cast Cb / Cr, measured | Saturation, code | Saturation, measured |
|---|---|---|---|---|
| Black and White | std / std | 0 / 0 | 0 | 0 |
| Retro | −8 / +2 | −27 / +19 | 0.90 | 0.88 |
| Dog Eye | +25 / −5 | +10 / +8 | 1.20 | 1.09 |
| Sunset | std − 18 / std + 22 | −28 / +28 | 1.80 | 1.76 |
| Beauty | variable / 0 | 0 / −2 | 1.60 | 1.61 |
| Gothic Style | +5 / −2 | +7 / −6 | 0.24 | 0.25 |
| Soft | −18 / +12 | −23 / +14 | 0.70 | 0.75 |

- **B is not contrast and A is not brightness.** Both shift the colour: A
  along Cb (positive = blue), B along Cr (positive = red). With Soft and
  Sunset the cast follows the numbers while the brightness hardly changes.
- **The default saturation is about 50**, not 32. With that, every filter
  except Dog Eye fits to about 0.05. The value is inferred from the photos,
  not read from the firmware.
- **The default for A and B is 0:** Black and White uses both defaults and
  comes out exactly colourless.
- **Brightness and contrast come from the tone curve:** Retro pulls the
  shadows down, Beauty lifts them and gets flatter, Gothic Style brightens
  the midtones.
- **The rest of the cast is the warmth x.** What A and B do not explain
  follows x: Retro (90) −19/+17 in Cb/Cr, Dog Eye (80) −15/+13, Sunset (70)
  −10/+6, Soft (70) −5/+2, Gothic Style (50) +2/−4. The correlation with
  log(x/64) is about 0.95, from only five points. An earlier version of this
  page suspected a tone curve per colour channel; that is no longer needed.

EXIF is no help here: every photo claims 1/200 s, ISO 100 and f/2.6. So auto
exposure adjusting between two photos can't be ruled out.

### A filter of your own

`tools/cws100_bw_filter.py` turns Gothic Style into a high-contrast black and
white. It only changes numbers: A, B and saturation become 0, and the filter
gets its own tone curve at `0xEB420`, which otherwise only an effect without a
button uses. Then it repacks the program. Tried on a camera: it starts, the
photos have no colour at all and deep blacks.

The name on the display is English string 7 in `GPRS.PAK` (filter number + 1);
`--name` replaces it. The voice announcement stays; mute it with
`gp_cardvr_patch.py`.

### Film looks

The same script can turn the other six filters into looks after films. They are
approximations by eye, not measured on film.

| Option | Replaces | Name | A / B | Saturation | Warmth x | Look |
|---|---|---|---|---|---|---|
| `--gold` | Dog Eye | Gold | −10 / +5 | std + 5 | 74 | Kodak Gold: warm, soft, lifted shadows |
| `--chrome` | Beauty | Chrome | +4 / 0 | std + 6 | 62 | Ektachrome 64: cool, contrasty, deep blacks |
| `--orwo` | Soft | Orwo | −4 / −4 | 38 | 70 | ORWO Wolfen NC 500: muted, greenish |
| `--hp5` | Black and White | HP5 | std | 0 | std | Ilford HP5: bright midtones, open shadows |
| `--800t` | Retro | 800T | +7 / −5 | 44 | 54 | CineStill 800T: cool, teal shadows, for lamp light |
| `--velvia` | Sunset | Velvia | 0 / +2 | std + 20 | 66 | Fuji Velvia: vivid colours, high contrast |

- **Default tables:** the tuning structure at `0xEDCE0` points to the default
  tone curve (`0xEC1AC`), a second curve for the dark (`0xEDE00`) and the
  colour matrix (`0xEC7FC`): 84 −16 −3 / −16 77 2 / −5 −19 88, where 64 is 1.0.
- **New tables:** each look has a curve of its own, applied on top of the
  default curve, and all but HP5 a matrix whose rows add up to 64, so that grey
  stays grey. They overwrite the curves of Beauty and Retro and the tables of
  effects that no button selects. The filters load the pointers of those
  effects, so those effects would now look wrong.
- **Checked in an emulator:** all seven effect functions, switched on and off.
  Only the looks change, and they pass on exactly the planned values.
- **Tried on a camera:** two series of an indoor subject with all eight filters. The looks
  were first computed from a Standard photo (undo the default curve and matrix,
  apply the new ones). Median Y/Cb/Cr of matched blocks, planned and in the photo:

| | dark, planned | photo | mid grey, planned | photo | red, planned | photo |
|---|---|---|---|---|---|---|
| Gold | 28/−13/6 | 29/−14/4 | 105/−21/12 | 105/−19/8 | 78/−42/78 | 82/−44/73 |
| Chrome | 8/2/0 | 9/0/0 | 83/4/−5 | 83/3/0 | 59/−27/79 | 52/−24/67 |
| Orwo | 26/−6/−3 | 26/−7/−4 | 96/−9/0 | 95/−8/−2 | 75/−25/49 | 72/−31/47 |
| HP5 | 16/0/0 | 16/0/0 | 106/0/0 | 107/0/0 | 68/0/0 | 67/0/0 |
| 800T | 24/5/−6 | 23/5/−5 | 95/15/−17 | 93/7/−11 | 64/−13/45 | 67/−13/42 |
| Velvia | 9/−2/1 | 10/−3/1 | 89/−5/2 | 90/−1/2 | 68/−37/109 | 56/−31/92 |

For the plan the warmth counts as (x/64)^0.6, a rough choice because the older
test photos show less warmth than x alone would give.

### Photo size

The size setting (`+0x10` in the settings struct) picks the target size at
`0xE61C`. In the original firmware the source is always 1856×1392. Going by
the code that is cut from the middle of the 2328×1748 sensor image, not scaled down (derived). The size
itself is proven: enlarging leaves a periodic trace, and photos with 8 and
5 MP both give 1856×1392.

A short press of ON/OFF counts the setting down from 3 (8 MP) to 0 (48 MP) and
then starts at 3 again (`0x3286C`). `--with-5mp` makes it start at 4, so 5 MP
(2592×1944) follows 48 MP. Tried on a camera.

`--with-native` starts at 5 and turns that unused size, 3 MP, into 1856×1392:
the source image without enlarging. The order is then 8, 12, 20, 48, native,
5, 8. The scaler still runs, with a factor of exactly 1. Tried on a camera:
the photos are 1856×1392, clean up to the edges, and the trace of the
enlarging is gone. They are 2.6 MP; the label in the firmware for this size
is "3M".

`--only-native` always takes photos in that size: the getter of the setting
(`0x247C8`) returns 5 whatever is stored, and the short press of ON/OFF is
ignored. The long press still switches the camera off. Tried on a camera.

`--only-wide` does the same with a larger part of the sensor: source, output
of the image processor and photo are all 2304×1728 (`0xE6B4`–`0xE6D8`, 4 MP).
The camera code centres that part itself (`0x10ABC`). The picture shows about
24 % more in width and height, and has no trace of enlarging. The frame
buffer for a photo grows from 3.9 to 6.0 MB (width × height × 1.5, `0x19864`).
Tried on a camera with all eight filters: nine photos, all 2304×1728, without
seams, black corners or damaged edges. The corners are softer than the middle.
Not measured: how much darker the corners get.

The display takes the label from a table at `0xE8800`, one entry per size
(`0x31764` draws it). `--only-wide` changes the entry for size 5 from "3M"
to "4M". Tried on a camera.

### Noise filter and JPEG quality

The painted look of indoor photos comes from the noise filter of the image
processor (register `0xD0800280`: bit 0 on/off, bits 4–7 and 8–11 strength,
bits 12–14 level). The firmware names its function `drv_l2_CdspSetHbNr`. The
exposure control (`0x4E5B4`) sets it by sensor gain:

| Gain | Strength | Level |
|---|---|---|
| from `0x1C00` | 3, 3 | 2 |
| `0x1400` – `0x1BFF` | 3, 3 | 1 |
| below (daylight) | 0, 0 | 0 or unchanged |

`--noise-filter low` always uses 0, 0 and level 0, `--noise-filter off` also
clears the on/off bit. Both act on all photos. Smoothing of the colours is
separate and stays as it is. In an emulator the changed code
writes the expected register values for every gain range. On a camera, flat
areas now show grain instead of smears; fine print still looks slightly drawn.

The camera saves photos with JPEG quality 94 and 4:2:0 colour (`0x111E8`, the
table in the photos is the standard one for 94). The function that builds the
table (`0x7967C`) gives the standard tables up to 100. Native photos with
artificial grain, saved again on a computer:

| Quality | Error in brightness (rms) | File size |
|---|---|---|
| 94 | 2.3 | 940 KB |
| 96 | 1.6 | 1150 KB |
| 98 | 0.8 | 1400 KB |
| 100 | 0.3 | 1800 KB |

With the noise filter on there is hardly any detail to gain. Without it,
`--jpeg-quality 97` is a good value; tried on a camera, the photos carry the
table for 97 and are 700 to 800 KB instead of about 380 KB.

The sharpening strength (register `0xD0800290`, bits 16–23) is 70 in daylight
and 50 in the dark, from the bytes at `0x1AFA7F` and `0x1AFA84` in the
program. The firmware computes two steps between them. `--sharpening 50` sets
both to 50 percent, 35 and 25. Tried on a camera with the noise filter off: the
halos at strong edges drop from about 5 to 2.5 percent of the step, the edges
get about half a pixel wider (4.1 to 4.6 pixels), and the grain stays the same.
Fine print still looks slightly drawn, so that does not come from the
sharpening alone.

## Display, audio, controls

| | | |
|---|---|---|
| Display | TFT 160×80 (0.96"), controller **JD9850**, over SPI | proven (`tft_JD9850_init`, `TFT_SPI_send_buffer`) |
| Audio | 16-bit DAC, amplifier and speaker switched by GPIO | proven ("open Speaker") |
| Sounds | 20 WAV files, 16/24 kHz mono, fixed volume (level 8 of 0–16) | proven |
| Buttons | shutter, ON/OFF, FILTER; pins in [Buttons, LED and switches](#buttons-led-and-switches) | proven (key handlers) |
| Flash | LED next to the viewfinder, slide switch OFF / ON / AUTO on the back | seen on the camera; switch and flash output proven, see below |
| Clock | RTC with its own supply, "Ext RTC" in the SDK; set with `timeset.txt`, see [clock.md](clock.md) | proven, supply per vendor |
| Battery | BL-5B (Nokia format), 800 mAh, 2.96 Wh; voltage measured by the ADC | manual, ADC proven ("battery_value") |
| USB | USB 2.0 device, mass storage only ("GENPLUS USB-MSDC DISK") | proven |
| Card | microSD over SD 2.0 | proven |

## Buttons, LED and switches

The GPIO driver numbers pins as `port × 16 + bit` (port A = 0). Each port
has a register block at `0xC000_0000 + port × 0x20`: `+0x00` input,
`+0x04` output, `+0x08`/`+0x0C` direction and attributes (read `0x47EE4`,
write `0x47F20`). The pin names below (IOC12 = port C, bit 12) follow that
numbering; where the pins come out of the QFN64 package is not known.

### Buttons

A table of six keys (`0x1FD6E4`, set up in `0x21A80`) holds pin and handler
for each. A task polls them (`0x21EA8`) and counts how long a key is held.

| Key | Input | Active | Action | Confidence |
|---|---|---|---|---|
| ON/OFF | `0xD000_0068` bit 3, not a GPIO | – | must be held for a moment at power-on, else the camera switches off again ("pwr key short press"); held while running: power off | proven |
| Shutter | IOC13 (`0x2D`) | low | fires while still held, after 8 polls | proven |
| FILTER | IOC3 (`0x23`) | **high**, the only one | short press: next effect (message `0x7042`, 8 effects, then back to Standard); long press: back to Standard (`0x7043`) | proven |
| (AF) | IOF9 (`0x59`) | low | template key, no button on the camera | derived |
| (zoom in / out) | IOE6, IOE7 (`0x46`, `0x47`) | low | template keys, no buttons on the camera | derived |

Other keys: short press when released after more than 2 polls, long press
after 32 polls. Any key first only switches the backlight back on if it was
off (message `0x7032`).

Neither the program nor the bootloader reads FILTER (or any other key but
ON/OFF) at power-on. A key combination at start-up therefore has no meaning
in the firmware. Whether the boot ROM samples a pin for a special boot mode
is not known; it is not part of the update file.

### Flash

| | | |
|---|---|---|
| Switch | three inputs, active low: IOF8 (`0x58`) = AUTO, IOF7 (`0x57`) = ON, IOF6 (`0x56`) = OFF; polled while running and read once at power-on | proven ("FLASH_LED_auto/on/OFF") |
| Setting | settings struct `+0x1B`: 0 = OFF, 1 = ON, 2 = AUTO | proven |
| Output | not a GPIO: bit 14 of `0xD000_00AC` (`0x4C86C`) | proven |
| ON | flash on for every photo | proven |
| AUTO | flash only if a value from the exposure control (`0x5051C`) is above `0x10D` | comparison proven; which quantity it is (gain, exposure time) is open |

### Status LED

One LED on **IOC12** (`0x2C`), **lit when the pin is low**. One function
(`0x21E00`) sets it to one of four states; a timer toggles it for the two
blink states. While the camera powers off, every request is forced to "off".

| When | LED |
|---|---|
| normal start (ON/OFF held long enough, battery OK) | on, and stays on |
| taking a photo | on; off only if the capture fails |
| firmware update running | blinks fast (every timer tick) |
| update finished: "Upgrade OK" / "Upgrade Fail" | off / on |
| video recording (template, unreachable) | blinks slowly (every 4th tick) |
| power off (key, low battery, auto power off) | off |

The table is proven from the code. The board has **two LEDs** at the edge next
to USB (photo). The one next to the `TX` pad is **blue** and very likely this
status LED: it lit up while a programmer fed 3.3 V in through the flash chip,
with no USB connected, so the charger chip had no supply. The other one is
then probably the charge LED (derived); its colour is open.

The `TX` pad probably sits on the same line as this LED (derived from the
photo, not measured): a thin trace comes from a via, passes under the lower
resistor and seems to end at the pad, which sits right next to the outer contact
of the LED. No other trace to that contact is visible.

On the tested camera a blue LED lights when FILTER is held while switching
on, which the firmware does not explain (see above): it is either wired
outside the firmware (key line, charger) or a boot mode of the chip.

### Other pins

| Pin | Use | Confidence |
|---|---|---|
| IOB7 (`0x17`) | `dc_in`: USB power present, read together with the battery voltage | proven ("battery_value = %d,dc_in = %d") |
| IOF15 (`0x5F`) | USB connection state; set high at power-on | derived |
| IOC15 (`0x2F`) | set high after the start logo, probably display backlight | derived |

## Serial console (UART)

**Tried on 2026-12-25 and given up: no text ever arrived from the `TX` pad.**
The firmware's debug output (`printf`) goes to UART0 by default, but the pad
is probably the line of the [status LED](#status-led), not a usable console.

| | | |
|---|---|---|
| Output | `printf` (`0x5CEA0`) checks flags at `0x1AFAF8`: bit 0 = UART, bit 1 = ring buffer. Initial value `0x1`, never changed | proven |
| Device | UART0 at `0xC006_0000` (control `+0x08`, status `+0x10`); more devices at `0xC007_0000` and `0xC008_0000` | proven |
| Setup | in the system init (`0x48D80`): UART0 on, TX and RX on, **115200 baud** (`0x1C200`) | proven |
| Format | probably 8N1, 3.3 V | derived, not checked |
| Pins | unknown; the firmware does not name the pin mux in clear. The test pad `TX` may be UART0 sharing a pin with the status LED (IOC12) | open |
| Input | task name `task_uart_cmd_entry` and "UART RX DATA" strings exist; whether a command line runs is open | open |

![TX test pad below the two LEDs](img/cws100-board-tx.jpg)

What was seen, listening only, with the pad on the RX pin of an adapter:

| Test | Result |
|---|---|
| Voltage at the pad, camera on | about 3.2 V |
| Raspberry Pi Pico as receiver, 115200 baud | no data; it reported the line as low |
| CH340 adapter, watching only its RX LED | three pulses of about 0.7 s each, 1.7 s apart. That looks like a line being switched, but the data was not recorded |

These results do not fit together completely: 3.2 V and "low" contradict each
other, and a lit status LED would mean a low pin.

**Still open:** a recording that is known to cover power-on. The bootloader
has strings like "Romcode load BL time" and "Boot OK" and might print them
before the program takes the pin for the LED. To check, use an adapter set to
**3.3 V**, connect only the pad to RX and ground to ground, start recording
at 115200 baud, 8N1, and only then switch the camera on.

Sending commands would need the RX line, which has not been found. For
comparison: in the SDK of the sister family GPL326xx (ZTKVR)
UART0 is at `0xC006_0000` too, 115200 baud, on pins IOE2/IOE3; whether the
GPCV1167B uses the same pins is open.

## Recovery

Because the update runs inside the program, a program that no longer boots
can only be fixed with a programmer on the SPI flash. This is how the author
of recharmera rescued a Kodak Charmera (GPCV1235F, same family):

1. Open the camera (see [disassembly.md](disassembly.md)), battery and USB out,
   board out, shield can off. SOIC8 clip on the flash chip; pin 1 is at the dot.
2. Raspberry Pi Pico with `pico-serprog` as programmer, at 3.3 V.
3. Back up the whole flash first:
   `flashrom -p serprog:dev=/dev/ttyACM0:115200,spispeed=2M -r backup.bin`
   (read twice, compare checksums). Wiring, pictures and checks:
   [flash-dump.md](flash-dump.md).
4. To recover: `flashrom … -E`, then `flashrom … -w backup.bin`.

On the CWS 100 use [`tools/spi_dump.py`](../tools/spi_dump.py) and
[`tools/spi_restore.py`](../tools/spi_restore.py) instead: flashrom 1.6.0 does
not know the chip (`5E 40 15`) and refuses to write to chips it cannot find.
Backup and writing back both work on the real camera; so far only two sectors
with settings had to be restored, not a broken firmware. Steps:
[flash-dump.md](flash-dump.md#writing-the-backup-back).

A USB download mode of the boot ROM only shows up in Generalplus factory
tooling (load a stub into RAM that writes the flash). Whether it engages
with broken firmware has not been tested by anyone.

## Template leftovers

The firmware is built from a dashcam/action-cam template. In the code but
unreachable on this camera:

- Wi-Fi stack for an iComm chip (SSV6xxx) with DHCP server and SmartConfig
- video recording (H.264, MJPEG, AVI/MP4), rear camera, digital zoom
- webcam (USB Video Class), USB menu (charge / mass storage / PC camera)
- autofocus sounds, motion detection, video timestamp
- a settings menu with 18 items, replaced by the file `Setting.txt`

A typical cheap platform: one SoC for many products, one firmware template
for all of them, features switched off by configuration rather than left out.

## Sources

- How the analysis was done: [analysis.md](analysis.md)
- charmera-raw, charmera-film-mods and charmera-toolkit: image processor of
  the Kodak Charmera, see [other-cameras.md](other-cameras.md)
- Generalplus GPCV1167B product page:
  https://www.generalplus.com/GPCV1167B-dlBsN-1LVuQLvLN5008SVpnSNproduct_detail
- lr-m, GPCV11_Patch_and_Flash_OTA: patcher and Wi-Fi update for camera
  glasses with GPCV1167B: https://github.com/lr-m/GPCV11_Patch_and_Flash_OTA
- Linux SDK for GPL32900B (CDSP driver, effect parameters):
  https://github.com/wuxuefu/GPCV
- recharmera, notes on the Kodak Charmera (PR #1), recovery with SOIC8 and
  Pico: https://github.com/aschenbecherwespe/recharmera
- ttoopp, cws100: teardown of the CWS 100 with photos of the main board:
  https://github.com/ttoopp/cws100
- ZTKVR, SDK of the GPL326xx family: https://github.com/wythe-lin/ZTKVR
