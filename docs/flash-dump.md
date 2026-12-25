# Bauhn CWS 100: backing up and restoring the flash

How to read the firmware flash with a SOIC8 clip and a Raspberry Pi Pico, and
how to write the backup back.
Make this backup before you flash anything of your own: if a firmware no
longer boots, it is the way back.

**Status:** done on one CWS 100. The dump matches the firmware file installed
on that camera byte for byte. Writing back worked on the same camera: two
sectors with settings were restored, the whole chip then matched the backup,
and the camera started and took a photo. Restoring a **broken firmware** has
only been done in simulation.

## What you need

- the opened camera with the shield can off, see [disassembly.md](disassembly.md)
- a SOIC8 clip with its adapter board
- a Raspberry Pi Pico with
  [stacksmashing/pico-serprog](https://github.com/stacksmashing/pico-serprog)
  (hold BOOTSEL while plugging it in, then copy the `.uf2` file onto it)
- jumper wires, a multimeter with continuity test
- Python 3 on Linux, for [`tools/spi_dump.py`](../tools/spi_dump.py) (flashrom
  does not know this chip, see below)

The project offers no finished `.uf2`. Building it takes the Pico SDK (1.5.1
worked), `cmake` and `arm-none-eabi-gcc`.

A CH341A programmer also works in principle, but many of them put 5 V on the
data lines. The flash takes 3.6 V at most. Measure first, or use the Pico.

## The chip

The flash is the 8-pin chip marked `T25S16`. The dot marks pin 1.

![Flash chip T25S16 with pin names](img/flash-dump-chip.jpg)

## The adapter board has a misprint

On our adapter the rows read 1, 2, 3, 4 on the left and 8, 7, **3**, 5 on the
right. The second "3" is **pin 6**, the clock:

![Adapter board with corrected labels, pin 6 is printed as 3](img/flash-dump-adapter.jpg)

Two more traps:

- **The holes next to the numbers do not follow the rows.** On ours a trace
  runs from row 7 to the outer hole in row 6. Use the pins of the connector.
- **The ribbon cable can be plugged or built differently.** The red wire is
  usually pin 1, but do not rely on it.

So check with the multimeter, from each contact in the tip of the clip to the
pin where you will attach the wire. Write down all eight before connecting
anything.

## Wiring

| Flash pin | Signal | Pico |
|---|---|---|
| 1 | CS# | GP1 (pin 2) |
| 2 | DO / MISO | GP4 (pin 6) |
| 3 | WP# | leave open |
| 4 | GND | GND (pin 3) |
| 5 | DI / MOSI | GP3 (pin 5) |
| 6, printed "3" | CLK | GP2 (pin 4) |
| 7 | HOLD# | leave open |
| 8 | VCC | 3V3 OUT (pin 36), **never VBUS or VSYS** |

The Pico pins are those of stacksmashing's version. Other forks use
different ones. On a breadboard it looks like this; the adapter sits across
the middle gap, so that opposite pins stay separate:

![Pico and adapter on a breadboard with the six wires](img/flash-dump-wiring.jpg)

## Reading

1. Take the battery out of the camera and unplug its USB cable. The Pico
   supplies the flash.
2. Wire up the Pico while it is **not** plugged in.
3. Put the clip on the chip, pin 1 at the dot: the corner next to the screw,
   on the side of the SoC. It has to sit straight and all the way down.
4. Check the seat with the continuity test, still without power:
   - GND of the Pico to the metal shell of the camera's USB socket: beep
   - the CS# wire to leg 1, the VCC wire to leg 8: beep
   - VCC to GND: no lasting beep

   Do not skip this. Our first try gave only `ff`; after reseating the
   clip the chip answered.
5. Plug in the Pico. The blue status LED of the camera may light up, because
   the 3.3 V also feed part of the board. If the Pico gets warm or does not show
   up as a serial port, unplug it and check the wiring.

   ![Clip on the flash chip, blue LED lit](img/flash-dump-clip.jpg)

6. Read the flash:

   ```sh
   sudo python3 tools/spi_dump.py /dev/ttyACM0 cws100-flash.bin
   ```

   The script reads the ID, then the whole chip twice at 1 MHz. It saves
   the file only if both reads are the same. It sends read commands only.

When done, unplug the Pico first and take the clip off afterwards.

### Why not flashrom?

flashrom 1.6.0 sees the ID `5e 40 15` but has no entry for it and reports "No
EEPROM/flash device found". Reading can be forced with `-f -c <other chip>`,
but in a test with its simulated programmer flashrom then also tried to
**write** a status register to lift a write protection. Better not on the only
copy of your firmware.

## Is the backup good?

- The script reports `both reads are the same`.
- The file is 2,097,152 bytes (2 MB).
- The file starts with `SPII`, and `GPCODEROM` is at `0x1_0000`:

  ```sh
  od -A x -c -N 16 cws100-flash.bin
  od -A x -c -j 0x10000 -N 16 cws100-flash.bin
  ```

- It contains the resources. `list` should print sounds and images. The first
  line "unknown firmware" is normal, a dump is never the exact update file:

  ```sh
  python3 gp_cardvr_patch.py list cws100-flash.bin
  ```

- The first 1,934,336 bytes equal the update file you installed last:

  ```sh
  cmp -n 1934336 cws100-flash.bin gp_cardvr_upgrade.bin && echo same
  ```

  The camera's settings follow at `0x1E_0000`, see
  [hardware.md](hardware.md#settings-log-behind-the-firmware).

Keep a copy somewhere other than your computer. Do not publish the file: it
contains the manufacturer's firmware and your camera's settings.

## If it does not work

| What you see | Try |
|---|---|
| ID all `ff` | the data line is held high but the chip does not answer: clip off by one pin (move it towards the screw), no contact at CS#, GND or CLK |
| ID all `00` | the data line is open: no contact at MISO, or a wire in the wrong row |
| ID changes from try to try | loose contact: reseat the clip |
| `reads differ` | the SoC gets power too and may use the flash at the same time. Try `--speed 500000`, shorter wires |

## Writing the backup back

[`tools/spi_restore.py`](../tools/spi_restore.py) needs `spi_dump.py` in the
same folder. Wiring, power and the seat of the clip are the same as for
reading: battery and USB out, the Pico supplies the chip.

1. **Test first.** This writes a pattern to the last 4 KB sector, reads it back
   and erases it again. It refuses if that sector is not empty:

   ```sh
   sudo python3 tools/spi_restore.py /dev/ttyACM0 --test
   ```

2. **Compare.** Without `--write` nothing is written:

   ```sh
   sudo python3 tools/spi_restore.py /dev/ttyACM0 cws100-flash.bin
   ```

   A few differing sectors from `0x1E_0000` on are normal: the camera appends
   its settings there. If far more differ than you expect, check the clip.

3. **Write**, with the checksum you noted when making the backup:

   ```sh
   sudo python3 tools/spi_restore.py /dev/ttyACM0 cws100-flash.bin \
     --write --sha256 <checksum>
   ```

4. After `RESTORE OK`, unplug the Pico, take the clip off, put the battery back
   and switch the camera on.

What the script does and does not do:

- It saves the current contents to `<image>.replaced-<time>` first.
- It rewrites only the sectors that differ, checks each one, and reads the
  whole chip again at the end.
- It refuses other chip IDs, a set write protection, a wrong checksum and
  images that are not a full dump. An update file from the SD card is too
  short, it does not work here.
- It never erases the whole chip and never writes a status register.

If it ends with `NOT DONE`, the flash may be half written. Do not start the
camera, reseat the clip and run the same command again. It continues with the
sectors that still differ.
