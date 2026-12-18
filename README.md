# split-print v2

A split, column-staggered, hot-swap keyboard in the spirit of the Lily58 / Sofle / Corne,
and the successor to [split_print](../split_print). Each half has an on-board
Raspberry Pi **RP2350A**, a USB-C port for the computer, a second USB-C port that links the
two halves, and — at every key — **both** a Kailh MX hot-swap socket and a Kailh Choc v1
hot-swap socket, so the same board takes standard *or* low-profile switches. Every row,
including the bottom one, is six keys in line with the columns — there is no thumb cluster. The case is
3D-printed: one bottom tray per half plus a top plate for whichever switch family is fitted.

| | 60-key | 48-key |
|---|---|---|
| Keys per half | 30 (6 columns × 5 rows) | 24 (6 columns × 4 rows) |
| PCB size (each half) | 146.0 × 106.8 mm | 146.0 × 87.7 mm |
| Case size (each half) | 151.6 × 112.4 mm | 151.6 × 93.3 mm |
| Matrix per half | 5 rows × 6 cols | 4 rows × 6 cols |

![layout](docs/img/layout_preview.png)

> **Status: design draft, not yet built.** The four PCBs pass KiCad's design-rule check
> (0 violations, 0 unconnected), their schematics pass ERC and match the boards net for net,
> and the case is checked against the placed parts, but nothing has been fabricated. Read [Known risks](docs/DESIGN.md#known-risks-and-what-has-not-been-verified)
> before ordering — in particular the **QMK / RP2350** situation and the part numbers.

## What is in this folder

| Path | What |
|---|---|
| `layout/layout.py` | Every dimension that the PCB and case share: key pitch, stagger, controller strip, mounting holes, stack-up |
| `pcb/circuit.py` | The controller circuit as data: parts, nets, GPIO assignment, part numbers |
| `pcb/generate_pcb.py`, `pcb/build.sh` | Builds the KiCad boards (placement, matrix routing, autorouting, ground pour, DRC) |
| `pcb/out/<variant>_<hand>/` | The KiCad 10 projects (`.kicad_pro`, `.kicad_sch`, `.kicad_pcb`) — open these to inspect or edit |
| `pcb/fab/<variant>_<hand>/` | **Order from here:** gerber zip, JLCPCB BOM + placement (CPL) files, schematic PDF, DRC and ERC reports, renders |
| `pcb/split_print_v2.pretty/` | The combined MX + Choc hot-swap footprint, the M2 mounting hole, the RP2350A footprint with split paste, and the footprints copied from Raspberry Pi's reference design |
| `pcb/reference/` | The MCU core layout copied (mirrored) from Raspberry Pi's RP2350A Minimal design, and its MIT licence |
| `case/case.py` | Parametric case (build123d) |
| `case/out/` | **Print from here:** `tray_*`, `plate_mx_*`, `plate_choc_*` as `.stl` and `.step` |
| `firmware/split_print_v2/` | QMK keyboard definition and default keymaps |
| `docs/DESIGN.md` | Design decisions, electrical description, stack-up, risks |
| `docs/BOM.md` | Full bill of materials |
| `docs/NETLIST.md` | Net-by-net connection list and MCU pin map |
| `tools/gen_schematic.py`, `tools/check_netlist.py` | Draws the schematic from `pcb/circuit.py`; proves schematic and board agree |
| `tools/` | Helpers (BOM, QMK generator, fit check, patch router, Freerouting jar) |

There are four different PCBs — `60_left`, `60_right`, `48_left`, `48_right` — because a
column-staggered half is the mirror image of the other and neither the switches nor the MCU
can be mirrored. Pick one variant; you need **one left and one right board** of it.

## 1. Order the PCBs

Files for each board are in `pcb/fab/<variant>_<hand>/`. They were prepared for JLCPCB but are
ordinary gerbers.

- **Board:** 2 layers, 1.6 mm, 1 oz copper, HASL or ENIG, any colour. Upload `*_gerbers.zip`.
- **Assembly (PCBA):** assemble the **bottom side**. Upload `*_bom_jlcpcb.csv` and
  `*_cpl_jlcpcb.csv`. This places the RP2350, flash, crystal, regulator, both USB-C
  receptacles, the two buttons and all diodes — 76 parts (60-key) or 70 parts (48-key) per board.
- Order the left and the right board as two separate designs (minimum 5 boards / 2 assembled each).

Before paying, in the fab's preview:

1. Check every part's **rotation and pin 1** (U1, U2, U3, U4, U5, the diodes, D1, L1). Fabs'
   rotation conventions differ from KiCad's and nearly always need a few manual corrections.
2. Confirm each **LCSC part number** in the BOM is the part named beside it and is in stock.
   They were filled in from memory and have not been checked against the catalogue.
3. L1 is a polarised inductor: its dot goes on pad 1 (the +1V1 end, marked with a silkscreen
   dot). Check it in the placement preview and add that as an order note; see
   [DESIGN.md](docs/DESIGN.md#core-regulator).
4. Read the schematic PDF once against the datasheets. It is generated from the same data
   as the board, so the automatic checks cannot catch a wrong connection chosen there.

The hot-swap sockets are *not* in the assembly files — you solder those.

## 2. Buy the rest

Full list with quantities: [docs/BOM.md](docs/BOM.md). In short, per keyboard:

- Kailh hot-swap sockets: **MX** `CPG151101S11` and **Choc v1** `CPG135001S30`, one of each per key
  (fit both, or only the family you will use)
- Switches and keycaps: MX-style (3-pin, or 5-pin with the two side pegs clipped off), or Kailh Choc v1
- McMaster-Carr: 10 × M2 heat-set inserts **94180A307**; 10 × M2 flat-head screws —
  **92125A056** (M2 × 10) for the MX plate or **92125A054** (M2 × 8) for the Choc plate
- 8 stick-on rubber feet
- A USB-C cable to the computer and a **USB-C to USB-C** cable between the halves

## 3. Print the case

From `case/out/`, for your variant print:

- `tray_<variant>_left` and `tray_<variant>_right`
- `plate_mx_<variant>_left/right` **or** `plate_choc_<variant>_left/right`

Print the trays floor-down and the plates **top face down** (the switch-clip reliefs then need
no support). 0.2 mm layers, 3+ perimeters; PETG or PLA. No supports are needed apart from the
two USB openings in the tray wall, which bridge 12.4 mm.

If switches are too tight or too loose in your printer's output, change `PRINT_TOL` at the top
of `case/case.py` (or `mx_cutout` / `choc_cutout` in `layout/layout.py`) and re-run it.

![case](docs/img/case_60_left.png)

## 4. Assemble

1. **Test the bare boards first.** Plug each assembled PCB into a computer by its **USB** port
   (the left one of the two, seen from the top with the ports away from you). A new board has
   empty flash and should appear as a USB drive. If it does not, stop and debug before
   soldering 120 sockets.
2. **Flash the firmware** on both halves (section 5) and check that shorting the two pads of
   any switch position with tweezers types a character.
3. **Solder the hot-swap sockets** to the bottom of the PCB. The silkscreen outlines show
   which is which: the MX socket sits above the switch centre, the Choc socket below it. Tin
   one pad, hold the socket flat in its two holes, reflow, then solder the other pad.
4. **Heat-set inserts:** press the five M2 inserts into the tray bosses with a soldering iron
   at about 220 °C (PLA) / 250 °C (PETG) until flush.
5. Drop the PCB into the tray (it rests on the perimeter ledge, bosses and posts), lay the
   plate on top and fasten the five countersunk screws. Do not overtighten printed parts.
6. Press the switches through the plate into the sockets. Support the PCB from below at the
   key you are inserting if a switch is stiff, and check for bent pins.
7. Fit keycaps and feet, connect the halves **LINK to LINK** with the USB-C to USB-C cable, and
   plug either half into the computer by its USB port.

To change switch family later: pull the switches, swap the plate (and the screws for the
other length), and insert the other switches. The PCB and tray stay as they are.

> The **LINK** port is not a USB port: its data pins carry a serial link between the halves.
> It switches its 5 V on only when it detects the other half (a USB-C power sink) at the far
> end, so plugging a charger or computer into it by mistake does no harm; it just doesn't work.

## 5. Firmware (QMK)

The keyboard definition is in `firmware/split_print_v2/` (`sixty` and `fortyeight`);
see its [readme](firmware/split_print_v2/readme.md).

    ln -s "$PWD/firmware/split_print_v2" ~/qmk_firmware/keyboards/split_print_v2
    qmk compile -kb split_print_v2/sixty -km default

Both halves take the same firmware: left/right is read from a strap on the PCB and the half
that sees the computer's USB power becomes the master. Hold **BOOT** and tap **RESET**
(reachable with a toothpick through the two holes in the tray floor) to enter the bootloader,
then copy the `.uf2` to the drive.

Two things to know:

- **Upstream QMK does not support the RP2350 yet** (only the RP2040), as of November 2026.
  You will need a QMK fork with RP2350 support, or to wait for it to be merged. The
  definition is written so that only the `processor` line in `info.json` has to change.
- **QMK cannot use I²C between halves on ARM/RP2 controllers**, so the two link wires are used
  as a full-duplex serial link instead. The wires go to GP0/GP1, which are also an I²C pair,
  and the pull-ups are fitted, so I²C remains possible in hardware.

## Regenerating

Everything is generated from `layout/layout.py` and `pcb/circuit.py`; `build_all.sh` runs the
whole chain (KiCad 10, Java, and a Python with `shapely numpy matplotlib build123d`). Change
the stagger, switch pitch, controller strip or a pin and rebuild rather than editing outputs by hand.
After a rebuild, `tools/check_fit.py` confirms the tray bosses, posts and ledge still clear
the bottom-side parts.
