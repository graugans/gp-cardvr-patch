# Bauhn CWS 100: backing up the flash

How to read the firmware flash with a SOIC8 clip and a Raspberry Pi Pico.
Make this backup before you flash anything of your own: if a firmware no
longer boots, it is the way back.

**Status:** prepared from photos and the usual pinout of SPI NOR chips.
**Not tried on this camera yet.**

## What you need

- the opened camera with the shield can off, see [disassembly.md](disassembly.md)
- a SOIC8 clip with its adapter board
- a Raspberry Pi Pico with
  [stacksmashing/pico-serprog](https://github.com/stacksmashing/pico-serprog)
  (hold BOOTSEL while plugging it in, then copy the `.uf2` file onto it)
- jumper wires, a multimeter with continuity test
- `flashrom` on the computer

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
different ones.

## Reading

1. Take the battery out of the camera and unplug its USB cable. The Pico
   supplies the flash.
2. Wire up the Pico while it is **not** plugged in.
3. Put the clip on the chip, pin 1 at the dot. It has to sit straight.
4. Plug in the Pico. If it gets warm or does not show up as a serial
   port, unplug it and check the wiring.
5. See whether the chip answers. This only reads its ID:

   ```sh
   P=serprog:dev=/dev/ttyACM0:115200,spispeed=2M
   flashrom -p $P
   ```

6. Read it twice and compare:

   ```sh
   flashrom -p $P -r cws100-1.bin
   flashrom -p $P -r cws100-2.bin
   sha256sum cws100-*.bin
   stat -c '%s %n' cws100-*.bin
   ```

Reading does not change the flash. Do not use `-w` or `-E` here: they write
and erase.

## Is the backup good?

- Both checksums are the same.
- Each file is 2,097,152 bytes (2 MB, going by the chip's marking).
- The file starts with `SPII`, and `GPCODEROM` is at `0x1_0000`:

  ```sh
  od -A x -c -N 16 cws100-1.bin
  od -A x -c -j 0x10000 -N 16 cws100-1.bin
  ```

- It contains the resources. `list` should print sounds and images. The first
  line "unknown firmware" is normal, a dump is never the exact update file:

  ```sh
  python3 gp_cardvr_patch.py list cws100-1.bin
  ```

Keep a copy somewhere other than your computer. Do not publish the file: it
contains the manufacturer's firmware and your camera's settings.

## If it does not work

| What you see | Try |
|---|---|
| no chip found, ID all `00` or `ff` | reseat the clip, check pin 1, check CLK (the misprint) and swap of MISO and MOSI |
| the two files differ | reseat the clip, shorter wires, `spispeed=1M` |
| still unreliable | the main chip may be powered through the board and use the flash as well. Connect WP# and HOLD# to 3.3 V only after checking that they are not tied to ground |
| chip found but unknown to flashrom | note the ID it prints and open an issue. The JEDEC ID of the `T25S16` is not known yet |

Writing the backup back is described in [Recovery](hardware.md#recovery).
