# Setting the clock

Applies to the Bauhn CWS 100 firmware (`gp_cardvr_upgrade.bin`, SHA-256
`998915b6…71dfe9ac`). The camera has no menu and no date stamp. The time
appears only in the EXIF data of the photos (`DateTimeOriginal`). It is set
with a text file on the card.

Addresses refer to the unpacked program (`app.bin`, loaded at address 0),
see [analysis.md](analysis.md).

## Procedure

1. Connect the camera to a computer with USB and switch it on. After a few
   seconds the laptop icon appears and the card shows up as a drive.
2. In the root of the card (next to `DCIM`) create `timeset.txt` with the
   current local time on one line.

   Linux or macOS, run in the root of the card:

   ```sh
   date '+%Y/%m/%d %H:%M:%S ' | tr -d '\n' > timeset.txt; sync
   ```

   The file then holds for example `2026/12/24 14:39:00 `.

   Windows: double-click `update_time.bat` in the root of the card (see
   below).
3. Eject the drive, unplug the camera, take a test photo.
4. Check the time:

   ```sh
   exiftool -DateTimeOriginal DCIM/PICT*.jpg
   ```

The camera reads the file only while it is connected over USB (tested; the
code path that limits it to USB was not traced). It deletes the file after
reading it.

Set the clock again after the switch to or from daylight saving time, and
after the clock has lost power (see below).

## File format

The parser is at `0x426ac` and is called by the storage service
(`0x42c7c`). It opens `G:\timeset.txt`, reads one line and picks the format
from the position of the first separator:

| Separator at | Format read | Example |
|---|---|---|
| position 4 | `YYYY-MM-DD hh:mm:ss`, `YYYY/MM/DD hh:mm:ss`, `YYYY.MM.DD hh:mm:ss` | `2026/12/24 14:39:00` |
| position 2 | `DD-MM-YYYY hh:mm:ss`, `DD/MM/YYYY hh:mm:ss`, `DD.MM.YYYY hh:mm:ss` | `24.12.2026 14:39:00` |

The six numbers are read with `sscanf` (`%d/%d/%d %d:%d:%d` and the variants
with `-` and `.`), so leading zeros are optional and a trailing space or line
break does no harm.

- `2026/01/01 00:00:00` is ignored: the clock is not set.
- The set routine (`0x5ac50`) checks the values: month 1–12, day within the
  month, hour 0–23, minute and second 0–59, year after 1799. Invalid values
  print `fail...` on the serial console and change nothing.
- After reading, the file is deleted (`0x88864`, the same delete call the
  firmware update uses for its file), whether it was used or ignored.
- If the file is missing or empty: `timeset.txt no exist or is bad`.

There is no time zone. The camera stores local time as written.

## `update_time.bat`

If `G:\update_time.bat` is missing, the camera writes it to the card
(function `0x4223c`, from the resource `UPDATE_TIMEBAT` at flash offset
`0x1D_7800`). It is a helper for Windows:

```bat
@echo off
del timeset.txt
echo %date:~0,10% >> timeset.txt
echo %time:~0,-3% >> timeset.txt
(for /f "tokens=*" %%i in (timeset.txt) do set /p a=%%i<nul)>temp.txt
move /y temp.txt timeset.txt
del temp.txt
```

It writes date and time from the Windows locale and joins them into one
line. Both a German date (`24.12.2026`) and an ISO-like date (`2026/12/24`)
fit the table above. Locales with a month first (`12/24/2026`) do not: the
camera reads it as day 12 of month 24, which fails the check.

## Where the time is kept

![Clock](img/clock.svg)

The time is **not** stored in the SPI flash. It is held in the RTC block of
the chip (`0xC004_0000`):

- The RTC counts seconds. Its time-of-day registers (`+0x0`, `+0x4`, `+0x8`)
  are read at `0x49ffc`. The day count is written as a 48-bit second counter
  through the indirect registers `0x10`–`0x15` (`0x4a37c`) and read back at
  `0x4a51c`.
- The firmware adds a base day to it. The base is a Julian day number,
  `2461042` = **2026-01-01** (in the data section at `0x1AFAC8`). At start-up
  (`0x5a98c`) the firmware takes the base from the settings struct
  (`0x20E508 + 0x40`) if that field is not zero. A setter for the field
  exists (`0x25000`), but no code calls it, so the base never changes.
- Setting the clock (`0x5ac50`) turns the date into a Julian day, subtracts
  the base and writes days and seconds into the RTC.
- Reading the clock (`0x5aa2c`) adds the base back. An RTC that starts from
  zero therefore gives **2026-01-01 00:00** plus the time since it started.
  A time before the base also reads as 2026-01-01.

The SDK names the block "Ext RTC". Per the vendor, it has its own supply.

## What survives what

| Event | Clock | Why |
|---|---|---|
| Switching off | kept | the RTC keeps running |
| Firmware update (`gp_cardvr_upgrade.bin`, also patched) | kept | the update writes only the SPI flash; the RTC is not touched and the base day is the same constant in every build of this firmware |
| Battery removed or empty | depends on the hardware | if the RTC loses its supply, the camera starts again at **2026-01-01 00:00** and counts on from there |

Whether the RTC is backed by a capacitor or a cell of its own, and for how
long, is not visible in the firmware.

### Testing it (Linux)

Run the commands in the root of the card while the camera is connected over
USB. `exiftool` is in the package `libimage-exiftool-perl` (Debian, Ubuntu)
or `perl-Image-ExifTool` (Fedora).

1. Set the clock, then eject the drive and unplug the camera:

   ```sh
   date '+%Y/%m/%d %H:%M:%S ' | tr -d '\n' > timeset.txt; sync
   ```

2. Take a photo and check that the clock is right (step 4 below).
3. Remove the battery for a known time, for example one minute, insert it
   again and switch the camera on.
4. Take a photo, connect the camera over USB and compare its clock with the
   computer:

   ```sh
   f=$(ls DCIM/PICT*.jpg | tail -n 1)          # newest photo
   exiftool -s3 -DateTimeOriginal "$f"         # camera time
   date '+%Y:%m:%d %H:%M:%S'                   # computer time
   echo "behind by $(( $(date +%s) - $(exiftool -s3 -d %s -DateTimeOriginal "$f") )) s"
   ```

   The difference includes the time between the photo and the command, so
   take the photo just before connecting.

Repeat with a longer time (one hour, one day). If the photo is dated
2026-01-01, the RTC lost power within that time.

A photo dated 2026-01-01 means the clock lost power and has to be set
again.
