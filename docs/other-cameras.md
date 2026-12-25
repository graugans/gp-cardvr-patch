# Other cameras: two Generalplus platforms

Many cheap retro cameras use Generalplus chips, but not all of them use the
same chip or the same kind of firmware. This page tells the two platforms
apart that have come up so far, so that you know whether this repository
or another project is the right place for your camera.

If you are not sure, open an issue with the
[camera template](https://github.com/graugans/gp-cardvr-patch/issues/new?template=camera-support.md).

## The two platforms

| | **GPCV1167B** (this repository) | **GPCV1235F** (recharmera) |
|---|---|---|
| Known camera | Bauhn Vintage Digital Camera CWS 100 (Aldi Germany) | Kodak Charmera |
| Program | packed (`GPZP`), unpacked into RAM at start | runs directly from the flash |
| Firmware update | `gp_cardvr_upgrade.bin` in the card root, no check at all | file name pattern `JH_<model>*.bin`; the version is part of the **file name** |
| Battery | swappable BL-5B | built in |
| Video | no | yes (`MOVI….avi`) |
| Menu | none, settings via files | photo / video / settings |
| Tools and notes | this repository | [aschenbecherwespe/recharmera](https://github.com/aschenbecherwespe/recharmera) |

The GPCV1235F facts come from the notes in the recharmera repository (pull
request #1 there). recharmera has no licence file, so nothing is copied from
it here; go there for the details, including how its author brought a
bricked Charmera back with a SOIC8 clip and a Raspberry Pi Pico.

### How close are the two?

Read from the Charmera image `charmera-v012-2026-01-12-clean.bin` (SHA-256
`63e39684…0ccb1c`, from the-dumping-grounds, see below) with the tools in
this repository, nothing flashed:

| | Finding | Status |
|---|---|---|
| Boot header | the same `SPII` container with `SRIy` register init as the CWS 100 | proven |
| SDK | build paths name `GPCV1235F_WIFI_SingleCam_SDK_20191212` | proven |
| Peripherals | the same blocks: image processor (CDSP) at `0xD080_0000`, MIPI at `0xD0F0_0000`, SD at `0xD110_0000` | proven (`literals.py`) |
| Image processor | the same register setters, including the DMA buffers for YUV (`+0x300`–`+0x30C`) and RAW (`+0x310`–`+0x318`) | proven (`regacc.py`) |
| Exposure and white balance | the same library, by its version string: "GP$ v1.5.0 AE AWB library by Comi 20200318" in the Charmera (per Project Sirius), v1.6.3 of 20240422 in the CWS 100 | proven for the CWS 100 |
| Colour registers | black level `+0x018`, white balance `+0x0C0`–`+0x0D4`, colour cast and saturation `+0x00C`/`+0x014`, edges `+0x290`, table memory `+0x800` are used by both; the Charmera side comes from the notes of charmera-raw, charmera-film-mods and charmera-toolkit | proven for the CWS 100 |
| Video | no use of the H.264 block at `0xD150_0000` that the CWS 100 has; videos are AVI | derived |
| Clock | strings `time.txt` and `pwd.txt`, but no `timeset.txt`; how they are used was not traced | proven present |

So the register map in [raw.md](raw.md) holds for both chips; the program
around it is different.

Community notes say the Charmera came with two image sensors, an
OmniVision OV9732 (build v012) and a SuperPix SP140A (builds v006 and
v008_test), and that a build for one sensor does not drive the other. All
three builds report the same version stamp `202505201029`. That matches
what we saw on the CWS 100: the sensor settings are built into the
firmware.

### Charmera projects

| Project | What |
|---|---|
| [aschenbecherwespe/recharmera](https://github.com/aschenbecherwespe/recharmera) | reverse engineering notes and scripts, update format, recovery with SOIC8 clip and Pico |
| [li9i/charmera-toolkit](https://github.com/li9i/charmera-toolkit) | custom firmware, backups and fixes |
| [benbadio/keychain-camera-plus](https://github.com/benbadio/keychain-camera-plus) | custom firmware and a UVC webcam mode |
| [99z/charmera-ex](https://github.com/99z/charmera-ex) | custom firmware with releases |
| [SODA1127/charmera-st7735-lcd-patch](https://github.com/SODA1127/charmera-st7735-lcd-patch) | colour fix after swapping the LCD for an ST7735S module |
| [Qooaga/chromacrank](https://github.com/Qooaga/chromacrank) | colour and firmware research |
| [filmicgaze/charmera-raw](https://github.com/filmicgaze/charmera-raw) | RAW plus JPEG from one exposure, DNG converter |
| [Hyperlite-Media/charmera-film-mods](https://github.com/Hyperlite-Media/charmera-film-mods) | film looks; good notes on exposure, tone curve, white balance and sharpness |
| [yeahdef/charmera-print](https://github.com/yeahdef/charmera-print) | print photos on a Bluetooth thermal printer |
| [the-dumping-grounds/charmera-firmware-v012](https://github.com/the-dumping-grounds/charmera-firmware-v012) | factory image v012 (OV9732), for repair |
| [the-dumping-grounds/charmera-firmware-v008_test](https://github.com/the-dumping-grounds/charmera-firmware-v008_test) | factory image v008_test (SP140A), for repair |

The factory images are full 2 MiB chip images, not update files. Their
pages explain how to turn them into an update file, and warn not to copy
the raw image to the card. Before flashing anything, read your own
camera's chip: that copy is the only sure way back.

## Godox C100: the same update file

The Godox C100 also takes a `gp_cardvr_upgrade.bin`, and its program runs from
RAM like that of the CWS 100. Two projects patch its code:
[holofermes/godox-c100-mods](https://github.com/holofermes/godox-c100-mods) and
[kelleyvanevert/godox_c100](https://github.com/kelleyvanevert/godox_c100). The
first one can send the debug output to `LOG.TXT` on the card, which would
replace the UART. The sensor and the program differ: do not swap update files
between the cameras. Nothing of this was tried on the CWS 100.

## Which one is my camera?

These checks change nothing on the camera:

1. **Video.** Can the camera record video? Videos named like
   `DCIM/MOVI0001.avi` point to the GPCV1235F platform. The CWS 100 cannot
   record video at all.
2. **Battery.** A built-in battery points away from the CWS 100.
3. **Update file.** If the maker offers a firmware update, its name tells a
   lot: `gp_cardvr_upgrade.bin` is the GPCV1167B kind, `JH_….bin` the
   GPCV1235F kind.
4. **EXIF.** `exiftool PICT0001.jpg`: note Make, Model, Software and the
   image size. The CWS 100 writes `EF205C` as its model.

## Bauhn Mini Digital Camera ASMGA-1226-C (Aldi Australia)

Sold by Aldi Australia in December 2026 (SAP sellable ID 771656, after-sales
support by Tempo). The box lists a built-in rechargeable battery, a built-in
flash, photo and video, an LCD with vintage filters, a 16 GB card, a neck
chain and a keychain clip.

Built-in battery, video and the keychain format make the **GPCV1235F
platform likely**, as in the Kodak Charmera. This is a guess from the box,
not checked on a camera. No firmware update or manual for it could be found
online (December 2026).

What follows if the guess is right:

- The patch tool in this repository does not fit: different update format,
  different flash layout, different program.
- recharmera is the better starting point.
- The user guide here fits only in parts; whether `timeset.txt` works on it
  is unknown.

If you own one, the checks above and an issue with the results would settle
it.
