---
name: Is my camera supported?
about: Report a camera to check whether the guide or the patch tool fits it
title: "Camera: <brand> <model>"
labels: camera
---

**Camera**
- Brand and model (as printed on the box or label):
- Where bought (shop, country), year:
- Photo of the label or box (optional):

**Read-only checks** (nothing here changes the camera)
- [ ] On USB the camera shows up as a drive. Drive name / `lsusb` line:
- [ ] Files the camera creates on the card (e.g. `SD_CHECK.bin`, `update_time.bat`):
- [ ] Setting the clock with `timeset.txt` works (see the user guide):
- EXIF of one photo: output of `exiftool -Make -Model -Software -ImageSize PICT0001.jpg`

**Firmware**
- Is there a firmware update from the maker? Link:
- File name and SHA-256 (`sha256sum gp_cardvr_upgrade.bin`):

Please do not attach firmware files you are not allowed to share; a link to
the maker's download is enough.
