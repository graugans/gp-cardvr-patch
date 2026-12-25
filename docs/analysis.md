# How the firmware was read

A log of the analysis of the Bauhn CWS 100 (Aldi), December 2026: what was
done, in which order, with which tools, and how we knew whether a
conclusion held. The results are in [hardware.md](hardware.md).

The analysis was done by Claude (an AI assistant with shell access in VS
Code). The camera's owner asked the questions, flashed the files and
reported what the camera did. The camera was never opened.

## Starting point

- Goal: stop the camera from playing a jingle at power-on.
- Material: the printed manual, later the manufacturer's PDF, and the
  manufacturer's firmware update `FW-Update_CWS100_8MP-48MP.zip` with
  `gp_cardvr_upgrade.bin` (1.9 MB) and update instructions.
- No documentation of the file format, no datasheet, no SDK.

## Ground rules

1. **Work on copies only.** The original stays untouched, every generated
   file gets its own name.
2. **Checksum first.** Note the SHA-256 of the original
   (`998915b6…71dfe9ac`). The patch tool refuses to modify anything else.
3. **Keep sizes.** The first patch makes no resource larger or smaller,
   moves no offset and leaves the code untouched.
4. **A human flashes.** Whether a file goes onto the camera is the owner's
   decision, after the risk has been explained.
5. **Every statement gets a confidence:** proven (in the code, or observed on
   the camera), derived, vendor, open.

## Tools

| Tool | Used for |
|---|---|
| `unzip`, `sha256sum`, `ls -l` | unpack, checksum, size |
| Python 3 (`struct`, `zlib`, `re`, `hashlib`) | read formats, unpack, parse tables, patch |
| `tools/strings.py` | printable strings with offsets |
| `xxd` or `bytes.hex()` | look at headers and tables |
| capstone (via `uv run --with capstone`) | disassemble ARM code |
| the scripts in `tools/` | cross references, calls, parameters |
| Pillow | render the start screen as a 160×80 JPEG |
| `exiftool` | check EXIF of test photos (resolution, date) |
| `gh api`, `git clone --depth 1 --filter=blob:limit=…` | read other projects without downloading everything |
| web search, product pages | look up chip and sensor |

No IDA, no Ghidra: a disassembler and targeted cross references were enough
for these questions. Ghidra would make large functions more comfortable.

The scripts are in [`tools/`](../tools) (tests cover the parts that do not
need capstone):

| Script | What it does |
|---|---|
| `unpack_app.py` | unpack the program from the update file (start sector from `GPCODEROM`, raw deflate) |
| `strings.py` | printable strings with offsets |
| `xref.py` | where an address is stored as a constant, and the `ldr`s that load it |
| `calls.py` | every `b`/`bl` to a function, with constant arguments in `r0`–`r3` |
| `literals.py` | constants by 64 KB block, with keywords from debug strings (find peripherals) |
| `getters.py` | getters of the settings struct (pattern below) and their callers |
| `armdis.py` | ARM instructions word by word, constants and strings resolved |
| `cws100_filters.py` | parameters of all effect functions, grouped by function |

## Step 1: understand the container

Approach: dump strings with offsets and look for magic numbers.

- `SPII` at 0, `GPCODEROM` at `0x1_0000`, `GPZP` at `0x1_0200`, a table with
  `GP.\0` at `0xE_0000`, file names like `POWER_ON_LOGOJPG`.
- `GPZP` + data: try `zlib.decompressobj(-15)` (raw deflate without header)
  from `0x1_0204`. Result: 1,780,208 bytes starting with an ARM vector table
  (`18 f0 9f e5` = `ldr pc, [pc, #0x18]`). So: packed program, unpacked at
  address 0.
- Resource table: 24-byte entries, a 20-byte name with the type glued on
  (`WAV`, `JPG`, `GPZP`, `PAK`), then a sector index × 512. Pitfall: the
  table is sorted **by name**, not by offset. A resource's size only follows
  from the sorted offsets.

Check: the extracted WAVs have valid PCM headers, the JPEGs open, the GPZP
images unpack to RGB565 at 160×80.

## Step 2: first patch, data only

- Replace every WAV resource except `CAPTURE` (shutter) with silence of the
  same length: keep the WAV header, samples to 0 (128 for 8 bit).
- Render a new 160×80 JPEG start screen and write it into the old
  resource's slot, pad with zeros.
- After every patch: read the file again, check the table, note the checksum.

Observed on the camera: "starts silent and clicks", then the new start
screen. Proven: the update does not checksum the resources.

## Step 3: read the program

**Memory from the start-up code.** The reset handler (vector at `0x3C`)
copies data, clears BSS and sets the stacks. Its constants give code end,
data, BSS and stack location. `main` gets the end of the stacks as heap
start. The constant `0xFBDFFF` in `main` is the heap end, so 16 MB RAM.

**Names from debug strings.** The firmware has many `printf` strings with
function names ("ap_state_config_burst_get", "IMX371_cdsp_mipi_init"). A
string sits at an address, that address sits in the literal pool of the
function that prints it. `xref.py` finds the spot, `armdis.py` shows the
function. That way functions get names without a symbol table.

**Settings from a pattern.** The getters all look alike:
`ldr r3,[pc,#4]; ldrb r0,[r3,#off]; bx lr; .word 0x20E508`. Searching for
that pattern (`getters.py`) yields every field of the settings struct with
its offset. Who calls which getter (`calls.py`) tells what the field is for.

**`Setting.txt`** was found like this: string `G:\Setting.txt` → function →
parser reads 21 values `<NN` → calls 20 setters in a fixed order → setters
belong to fields → fields to menu pages and debug strings.

**Factory settings** are not in the code but in a 512-byte block in
`GPRS.PAK`, found via the function that runs when loading the settings
fails.

## Step 4: hardware from the firmware

- **Sensor:** strings `IMX371_cdsp_mipi_init`, "IMX371 2Lane 30fps", plus the
  sensor's only register table. Registers `0x0900`/`0x0901` (binning) and the
  output size show 2328×1748, so 4 MP.
- **Display:** `tft_JD9850_init`, `TFT_SPI_send_buffer`, the firmware name
  contains `JD9850_160x80`.
- **Peripherals:** `literals.py` counts constants by 64 KB block. The
  clusters at `0xC0xx_xxxx` and `0xD0xx_xxxx` are peripherals, strings in the
  same functions tell which.
- **Chip:** the firmware name contains `1167`. The Generalplus product page
  of the GPCV1167B matches in every point (ARM926, 16 MB DDR in package, SPI
  flash, 2-lane MIPI, ISP up to 5 MP). The ISP's 5 MP limit explains the
  binning of the 16 MP sensor.

## Step 5: update and risk

The string `G:\gp_cardvr_upgrade.bin` leads to the update function. Its
sequence (erase block, program pages, read back) and the lack of any check
in update and bootloader are described in [hardware.md](hardware.md). Main
consequence: the update runs inside the program. A program that does not
boot cannot repair itself.

## Step 6: other people's work as a cross-check

| Source | What it contributed |
|---|---|
| lr-m/GPCV11_Patch_and_Flash_OTA | same chip; confirms the header (`+0x17` start sector, `+0x2E` end sector), packing with `Z_FIXED`, and that modified code boots |
| wuxuefu/GPCV (Linux SDK GPL32900B) | source of the CDSP driver: meaning of brightness, contrast, saturation, hue, special modes |
| aschenbecherwespe/recharmera (PR #1) | sister model Kodak Charmera: recovery with SOIC8 clip and Pico, no USB update from the running program |
| wythe-lin/ZTKVR | sister family GPL326xx; UART0 at the same address, image processor different |
| Generalplus on GitHub | nothing on this chip family |

Repositories without a licence were only read, nothing was copied.

## Step 7: filters down to the registers

1. FILTER key → handler → callback with jump table → one function per filter.
2. Every filter function calls the same helpers. `cws100_filters.py` reads
   their constant arguments.
3. The helper builds a 16-byte struct and calls a dispatcher with command
   `0x30000015`. The dispatcher jumps through a table (`0x51FC8`) to the case
   that hands the struct to the register functions.
4. The register functions write `0xD080_000C`, `0xD080_0014`,
   `0xD080_014C`/`0150`, `0xD080_0154`.
5. Cross-check with the Linux SDK: same structure (`YbYcSatHue`), hue as
   sine/cosine with 64 = 1.0. Black and white sets saturation to 0, which
   proves the meaning of C and D.

6. Check against test photos: five series with every filter, aligned by phase
   correlation, Cb and Cr fitted against Standard. Result: A and B are colour
   casts in Cb and Cr, not brightness and contrast. Table in `hardware.md`.

## Step 8: is there a serial console?

1. `strings.py` and `grep -i uart`: strings like `task_uart_cmd_entry`,
   "R_UART1_STATUS".
2. The `printf` function is easy to find because almost every debug string
   goes to it (`calls.py`). It checks a flag word; its initial value is in
   the image's data section (`0x1`), and `xref.py` shows nobody changes it.
3. With bit 0 set it calls a send function for device 0 per character. The
   device table (`0x4E040`) maps 0 to `0xC006_0000`.
4. `xref.py` on `0x1C200` (115200) leads to the system init, which switches
   UART0 on and sets the baud rate.
5. Cross-check: in the ZTKVR SDK (GPL326xx) UART0 is at the same address.

Result: the console is on, only the pins have to be found.

## What went wrong, and why

| Mistake | How we noticed | Lesson |
|---|---|---|
| resource size from the next table entry | resources overlapped | sort the table by offset |
| USB menu and webcam described in the manual | the camera always shows only the laptop icon on USB | graphics in the image do not mean code uses them; check cross references |
| 12 MP taken for real resolution | the sensor's register table | check vendor claims against the hardware |
| length instead of end sector in the header | another project | hold values that happen to fit against a second source |
| disassembler stops at data | gaps in the listing | decode word by word, show data as `.word` |
| effect function boundaries off by one word | grouping calls by `push` | the effect functions start with `cmp r0, #imm` before the `push` |

## Try it yourself

1. Get the firmware from the manufacturer, note the checksum.
2. `python3 gp_cardvr_patch.py list gp_cardvr_upgrade.bin` lists the
   resources.
3. Patch data only (`--mute-except CAPTURE`, `--logo-text`), keep sizes.
4. Charge the battery, put the file into the card's root, switch the camera
   off and on.
5. If you want to change the program itself: first back up the flash with a
   clip and a programmer.

⚠️ At your own risk. A camera without a working program can only be rescued
with a programmer.
