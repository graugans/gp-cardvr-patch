# gp-cardvr-patch

Swap the sounds and the start screen in `gp_cardvr_upgrade.bin`, the
firmware update file of many cheap cameras and dashcams with a Generalplus
chip.

<p>
  <img src="docs/img/cws100-front.jpg" alt="Bauhn CWS 100 retro camera, front" width="49%">
  <img src="docs/img/cws100-start-screen.jpg" alt="Back of the camera with the patched start screen CHEGE" width="49%">
</p>

This GitHub repository is a mirror. Issues and pull requests are welcome
here; accepted changes are applied upstream and come back through the
mirror, so a PR will be closed rather than merged.

> **⚠️ Try this at your own risk!** Flashing modified firmware can brick
> your camera. If the update is interrupted or the camera rejects the file,
> the only way back may be a SPI flash programmer. Nobody here will replace
> your camera. Charge the battery fully before every update.

## User guide

A user guide for the Bauhn CWS 100 in English and German (A5, PDF), for
people who just want to use the camera: battery, setting the clock, memory
card, the truth about megapixels, firmware updates. Download it from the
[releases](https://github.com/graugans/gp-cardvr-patch/releases); the
sources are in [manual/](manual/).

## Is my camera supported?

Tested is only the Bauhn Vintage Digital Camera CWS 100 (Aldi, see the
table below). Many cheap retro cameras and dashcams use the same
Generalplus platform, but under other names and with other firmware.
Nothing here is known to work on them.

Some of them, like the Kodak Charmera and probably the Bauhn Mini Digital
Camera ASMGA-1226-C from Aldi Australia, use a different chip (GPCV1235F)
with a different update format. How to tell the platforms apart, and where
to go instead, is in [docs/other-cameras.md](docs/other-cameras.md).

You can check a lot without flashing anything:

1. Connect the camera via USB and switch it on. On Linux, `lsusb` showing a
   Generalplus device, or a drive named "GENPLUS USB-MSDC DISK", is a good
   sign.
2. Look at the card: does the camera create `SD_CHECK.bin` and
   `update_time.bat` in the root?
3. Try setting the clock with `timeset.txt` as described in the user guide
   and check the EXIF time of a new photo.
4. Run `exiftool PICT0001.jpg` and note Make, Model and Software.

If those match, the user guide will mostly apply. The patch tool also needs
the maker's firmware update file (`gp_cardvr_upgrade.bin`) for your model;
it refuses unknown files unless you pass `--force`, and you should not.

Please [open an issue](https://github.com/graugans/gp-cardvr-patch/issues/new?template=camera-support.md)
with the results, the model name and, if there is one, a link to the
firmware update and its SHA-256. Do not attach firmware files you are not
allowed to share.

## What it does

The update file contains the program code and, separately, a resource
region with WAV sounds and JPEG images. This tool rewrites **only
resources, in place**: every replacement keeps the size and position of the
original, the program code stays untouched.

- `--mute-except NAME …` replaces every sound with silence except the ones
  you name. `--mute-except CAPTURE` keeps the shutter click.
- `--logo FILE.jpg` or `--logo-text TEXT` replaces the start screen ("Hello").
  The JPEG must have the original's size (160×80 here) and fit its slot.
- By default the tool only patches firmware it was tested with (SHA-256 in
  `KNOWN`). Anything else needs `--force`.

## Tested with

| Camera | Firmware | SHA-256 of the update file |
|---|---|---|
| Bauhn Vintage Digital Camera CWS 100 (Aldi, art. 862085) | `EF205C_1167_SVN2566_JD9850_160x80_371_20261010__HELLO_48M` | `998915b6a94af42f…71dfe9ac` |

The firmware itself is not part of this repo. For the Bauhn camera it is
`FW-Update_CWS100_8MP-48MP.zip` from the manufacturer (gt-support.de). It
adds a resolution setting (8, 12, 20, 48 MP), all of them upscaled
(see below).

## Usage

```sh
unzip FW-Update_CWS100_8MP-48MP.zip
./gp_cardvr_patch.py list gp_cardvr_upgrade.bin
./gp_cardvr_patch.py patch gp_cardvr_upgrade.bin out/gp_cardvr_upgrade.bin \
    --mute-except CAPTURE --logo-text HELLO
```

`--logo-text` needs Pillow (`pip install pillow`), everything else only
Python 3.9+.

Then put `out/gp_cardvr_upgrade.bin` into the root directory of the memory
card (camera on USB as a drive), switch the camera off, unplug, switch it on
again. The update runs on its own. At the end the camera switches itself
off, that is normal: switch it on again.

If the camera ignores the file, it probably rejected the change: install
the original file the same way.

## Findings on the Bauhn CWS 100

- SoC: Generalplus GPCV1167B (ARM926EJ-S, 16 MB DDR in package), FreeRTOS.
  The update is flashed by the application itself from offset 0, with no
  checksum; a program that does not boot cannot repair itself.
- Debug output (`printf`) goes to UART0 at `0xC0060000`, 115200 baud, enabled
  by default. Pins unknown.
- 20 PCM sounds (16/24 kHz, mono): power on/off, shutter, button click,
  beeps, one announcement per filter, plus leftovers like autofocus and
  video that this camera never plays. There is no volume setting.
- The sensor is a Sony IMX371 (16 MP, MIPI 2-lane). The firmware has a
  single register table for it: full readout with 2×2 binning, output
  2328×1748 (about 4 MP). By default photos use only 1856×1392 of it (2.6 MP), going
  by the code the middle of the image. Every resolution setting is enlarged
  from that, so 8 to 48 MP add file size, not detail. The enlarging leaves a
  periodic trace in the photos that gives the same source size, 1856×1392.
- The firmware also knows 5 MP (2592×1944) and 3 MP (2048×1536), but the
  button skips them. `tools/cws100_bw_filter.py --with-5mp` adds 5 MP,
  `--with-native` also adds 1856×1392 without any enlarging,
  `--only-native` always uses that size, `--only-wide` always takes 2304×1728
  from a larger part of the sensor (all tried on a camera), see [docs/hardware.md](docs/hardware.md#photo-size).
- Indoor photos look painted because the noise filter goes up in the dark.
  `--noise-filter low|off` stops that, `--jpeg-quality 97` keeps more of the
  grain (the camera uses 94), `--sharpening 50` halves the halos at edges, see
  [docs/hardware.md](docs/hardware.md#noise-filter-and-jpeg-quality).
- The photo number comes from the card: the camera looks for the highest
  number under `DCIM` and continues with the next one (`0x3FB24`). On an empty
  card it starts at `PICT0000` again. So copy the photos to a folder per day,
  or leave the last one on the card, otherwise new photos can overwrite older
  ones with the same name.
- No RAW images: the image processor can write RAW10 frames to memory and
  the driver code is still in the firmware, but a constant flag keeps that
  path off. See [docs/raw.md](docs/raw.md).
- Eight filters: Standard, Black and White, Retro, Dog Eye, Sunset, Beauty,
  Gothic Style, Soft.
- On USB the camera always becomes a drive (laptop symbol). Graphics for a
  menu with *Charge / Mass Storage / PC Camera* and a webcam driver are in
  the firmware, but no code uses the menu.
- The clock is set with `timeset.txt` in the root of the card
  (`YYYY/MM/DD HH:MM:SS `), only while the camera is connected via USB.
  There is no date stamp. The time lives in the RTC, not in the flash, so a
  firmware update keeps it. See [docs/clock.md](docs/clock.md).
- The program part after the `GPZP` marker is raw deflate and decompresses
  with zlib. It reads an undocumented `Setting.txt`: 21 values of the form
  `<NN`, the last one must be `54`, the other 20 go into the settings that
  the camera keeps across power-off. What they mean is unknown. Writing
  wrong values there is a good way to brick a camera.

How to open the camera, with photos, is in
[docs/disassembly.md](docs/disassembly.md); the parts on the board are listed
in [docs/hardware.md](docs/hardware.md#main-board). An earlier teardown of the
same camera: [ttoopp/cws100](https://github.com/ttoopp/cws100).

## Analysis tools

`tools/` holds the small scripts used to read the Bauhn firmware. They work
on any 32-bit ARM image without symbols; addresses in the examples are for
the CWS 100 firmware above. How they were used is described in
[docs/analysis.md](docs/analysis.md); the findings are in
[docs/hardware.md](docs/hardware.md), opening the camera in
[docs/disassembly.md](docs/disassembly.md), backing up and restoring the flash in
[docs/flash-dump.md](docs/flash-dump.md), setting the clock in
[docs/clock.md](docs/clock.md), what the firmware offers for RAW images in
[docs/raw.md](docs/raw.md).

| Script | What it does | Needs |
|---|---|---|
| `unpack_app.py fw.bin app.bin` | unpack the program (GPCODEROM start sector, GPZP raw deflate) | – |
| `spi_dump.py /dev/ttyACM0 out.bin` | read the flash chip through a Pico with pico-serprog, read commands only ([guide](docs/flash-dump.md)) | Linux |
| `spi_restore.py /dev/ttyACM0 backup.bin` | compare a backup with the chip; with `--write --sha256 …` write the differing sectors back ([guide](docs/flash-dump.md#writing-the-backup-back)) | Linux |
| `strings.py app.bin` | printable strings with offsets | – |
| `xref.py app.bin 0xe74d8` | literal-pool words and the LDRs that load an address (who prints this string?) | – |
| `calls.py app.bin 0x555e4` | every B/BL to a function, with constant `r0`–`r3` | capstone (or `--no-args`) |
| `literals.py app.bin --min 0xc0000000 --strings` | constants by 64 KB block: finds peripheral blocks | – |
| `getters.py app.bin 0x20e508` | settings getters (`ldr r3,[pc,#4]; ldrb r0,[r3,#n]; bx lr`) and their callers | – |
| `armdis.py app.bin 3c 140` | A32 disassembly word by word, literals and strings resolved | capstone |
| `regacc.py app.bin 0xd0800000 0xd0900000` | loads and stores to a register range, per instruction (`--summary`: per register) | capstone |
| `cws100_bw_filter.py fw.bin out.bin` | turn Gothic Style into a high-contrast black and white; `--name` renames it, `--gold`, `--chrome`, `--orwo`, `--hp5`, `--800t` and `--velvia` turn the other filters into [film looks](docs/hardware.md#film-looks), `--with-5mp` adds 5 MP, `--with-native` 5 MP and 1856×1392, `--only-native` always takes 1856×1392, `--only-wide` always 2304×1728; `--noise-filter low\|off`, `--jpeg-quality 97` and `--sharpening 50` act on all photos ([details](docs/hardware.md#a-filter-of-your-own), CWS 100 only) | – |
| `cws100_filters.py app.bin` | colour cast, saturation and warmth parameters of every effect function (CWS 100 only) | capstone |

Run the capstone ones with `uv run --with capstone tools/armdis.py …`.
`tools/armutil.py` holds the shared helpers; `tests/test_tools.py` covers
the plain-Python parts.

## Tests

```sh
python3 -m unittest discover -s tests -v
```

The tests build a small synthetic firmware, no vendor file needed.

## License

Apache-2.0
