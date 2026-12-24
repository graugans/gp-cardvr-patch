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
