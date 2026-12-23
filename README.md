# gp-cardvr-patch

Swap the sounds and the start screen in `gp_cardvr_upgrade.bin`, the
firmware update file of many cheap cameras and dashcams with a Generalplus
chip.

> **⚠️ Try this at your own risk!** Flashing modified firmware can brick
> your camera. If the update is interrupted or the camera rejects the file,
> the only way back may be a SPI flash programmer. Nobody here will replace
> your camera. Charge the battery fully before every update.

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
again. The update runs on its own.

If the camera ignores the file, it probably rejected the change: install
the original file the same way.

## Findings on the Bauhn CWS 100

- 20 PCM sounds (16/24 kHz, mono): power on/off, shutter, button click,
  beeps, one announcement per filter, plus leftovers like autofocus and
  video that this camera never plays. There is no volume setting.
- The sensor is a Sony IMX371 (16 MP, MIPI 2-lane). The firmware has a
  single register table for it: full readout with 2×2 binning, output
  2328×1748 (about 4 MP). Every resolution setting is scaled from that
  image, so 8 to 48 MP add file size, not detail.
- Eight filters: Standard, Black and White, Retro, Dog Eye, Sunset, Beauty,
  Gothic Style, Soft.
- On USB the camera always becomes a drive (laptop symbol). Graphics for a
  menu with *Charge / Mass Storage / PC Camera* and a webcam driver are in
  the firmware, but no code uses the menu.
- The clock is set with `timeset.txt` in the root of the card
  (`YYYY/MM/DD HH:MM:SS `), only while the camera is connected via USB.
  There is no date stamp.
- The program part after the `GPZP` marker is raw deflate and decompresses
  with zlib. It reads an undocumented `Setting.txt`: 21 values of the form
  `<NN`, the last one must be `54`, the other 20 go into the settings that
  the camera keeps across power-off. What they mean is unknown. Writing
  wrong values there is a good way to brick a camera.

## Tests

```sh
python3 -m unittest discover -s tests -v
```

The tests build a small synthetic firmware, no vendor file needed.

## License

Apache-2.0
