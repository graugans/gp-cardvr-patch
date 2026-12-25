# Bauhn CWS 100: hardware read from the firmware

Datasheet of the retro camera sold by Aldi (art. 862085). Our own camera has
**not been opened**. Except for [Main board](#main-board), which relies on
photos from another project, everything here comes from the manufacturer's firmware
update (`FW-Update_CWS100_8MP-48MP.zip`, version
`EF205C_1167_SVN2566_JD9850_160x80_371_20261010__HELLO_48M`) and from the chip
vendor's product page. Every statement carries a confidence:

- **proven**: in the code, a debug string or a register table
- **derived**: concluded from addresses, sizes or calls
- **vendor**: Generalplus product page, not checked on the camera
- **photo**: visible in the teardown photos of ttoopp/cws100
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

Read from the photos in [ttoopp/cws100](https://github.com/ttoopp/cws100), a
teardown of the same model (art. 862085). Not checked on a second camera.

| Part | What the photos show | Status |
|---|---|---|
| Board | `EF205C-MAIN-V03-20260327`: revision 3, 27 March 2026 | photo |
| SoC | QFN under a shield can, marked `16B` / `MGCA5F` / `2604`; no type name. `2604` is probably the date code (week 4 of 2026) | photo, date derived |
| Flash | 8-pin SOP next to the SoC, under the same shield can; marking not legible | derived |
| Crystal | 32.768 kHz next to the SoC, for the RTC | photo, purpose derived |
| Charger | SOP-8, marking reads like `JL4056D`: a linear single-cell Li-ion charger of the 4056 type | marking hard to read, type derived |
| Supplies | two 5-pin converters with an inductor each on the display side, four more SOT-23 size parts under the shield can | derived |
| Reset | unpopulated footprint `RESET` at the board edge next to USB | photo |
| UART | label `TX` at the same edge; which pad belongs to it is not visible | photo, use as UART derived |
| Battery | three spring contacts | photo |

The back cover is held by clips all around; no cable is attached to it. SoC
and flash are on the side facing the lens, so the board has to come out to
reach them.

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

The update file is 1,934,336 bytes (`0x1D_8400`), so it fits a 2 MB
(16 Mbit) flash. The part may be larger; the file does not tell. Maker and
type of the flash are not in the firmware, the bootloader only reads the
JEDEC ID (`spi id: 0x%x`).

![Flash layout](img/flash-layout.svg)

| Offset | Size | Content |
|---|---|---|
| `0x00_0000` | 512 B | `SPII` header: load address, size, then register init values (`SRIy`, DDR and clocks among them) |
| `0x00_0200` | 56 KB | second-stage bootloader, runs in internal SRAM |
| `0x01_0000` | 512 B | `GPCODEROM` header |
| `0x01_0200` | 675 KB | program, `GPZP` + raw deflate, unpacks to 1,780,208 B |
| `0x0B_8C5C` | 157 KB | free |
| `0x0E_0000` | 993 KB | resources: table `GP.\0`, 20 sounds (WAV), images (JPEG, GPZP), `GPRS.PAK` with strings and factory settings |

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

The only check is the read-back. Neither the update nor the bootloader
checks model, version or a checksum of the file (proven: no comparison in
the update code, no CRC tables in the bootloader). The `GPCODEROM` header
holds only the start and end sector of the packed program (512-byte sectors
from `0x1_0000`: `+0x17` = 1, `+0x2E` = 1351, matching the file). The program
is packed with fixed Huffman tables (`Z_FIXED`). Another project has flashed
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

A custom filter would only change numbers in the program, no new code. But
the program then has to be repacked, see "Recovery".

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

Proven from the code; whether an LED is fitted on IOC12, and its colour,
is **open**. On the tested camera a blue LED lights when FILTER is held
while switching on, which the firmware does not explain (see above): it is
either wired outside the firmware (key line, charger) or a boot mode of the
chip.

### Other pins

| Pin | Use | Confidence |
|---|---|---|
| IOB7 (`0x17`) | `dc_in`: USB power present, read together with the battery voltage | proven ("battery_value = %d,dc_in = %d") |
| IOF15 (`0x5F`) | USB connection state; set high at power-on | derived |
| IOC15 (`0x2F`) | set high after the start logo, probably display backlight | derived |

## Serial console (UART)

The firmware's debug output (`printf`) goes **to UART0 by default**. That is
the most promising way to watch the camera work without flashing anything.

| | | |
|---|---|---|
| Output | `printf` (`0x5CEA0`) checks flags at `0x1AFAF8`: bit 0 = UART, bit 1 = ring buffer. Initial value `0x1`, never changed | proven |
| Device | UART0 at `0xC006_0000` (control `+0x08`, status `+0x10`); more devices at `0xC007_0000` and `0xC008_0000` | proven |
| Setup | in the system init (`0x48D80`): UART0 on, TX and RX on, **115200 baud** (`0x1C200`) | proven |
| Format | probably 8N1, 3.3 V | derived, not checked |
| Pins | unknown; the firmware does not name the pin mux in clear | open |
| Input | task name `task_uart_cmd_entry` and "UART RX DATA" strings exist; whether a command line runs is open | open |

For comparison: in the SDK of the sister family GPL326xx (ZTKVR) UART0 is at
`0xC006_0000` too, 115200 baud, on pins IOE2/IOE3. Whether the GPCV1167B in
QFN64 is the same must be found on the board: probe test points near the
chip with a logic analyser or a USB serial adapter (3.3 V!) while switching
on. The bootloader already prints lines like "Romcode load BL time" and
"Boot OK".

## Recovery

Because the update runs inside the program, a program that no longer boots
can only be fixed with a programmer on the SPI flash. This is how the author
of recharmera rescued a Kodak Charmera (GPCV1235F, same family):

1. Open the camera (photos: [ttoopp/cws100](https://github.com/ttoopp/cws100)), battery out, SOIC8 clip on the flash chip.
2. Raspberry Pi Pico with `pico-serprog` as programmer.
3. Back up the whole flash first:
   `flashrom -p serprog:dev=/dev/ttyACM0:115200,spispeed=2M -r backup.bin`
   (read twice, compare checksums).
4. To recover: `flashrom … -E`, then `flashrom … -w backup.bin`.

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
