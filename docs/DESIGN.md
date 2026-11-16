# split-print v2 — design notes

## Requirements and how each is met

| Requirement | Design |
|---|---|
| Split, column-staggered, Lily58 / Sofle / Corne style | 6 columns with Corne-style stagger (0, 0, 4.75, 7.125, 4.75, 2.375 mm), a bottom row of four keys under columns 2–5 plus two thumb keys fanned at 15° and 30° |
| 60-key and 48-key variants | 4 or 3 main rows + the 6-key bottom row; one parameter (`main_rows`) in `layout/layout.py` |
| RP2350 MCU | RP2350A (QFN-60) on each half with 16 MB flash, following Raspberry Pi's minimal reference circuit |
| USB-C to the computer | J1, with CC pull-downs, ESD protection, fuse |
| USB-C between halves on 4 universal pins | J2: VBUS, GND, D+ and D− — the four conductors every USB-C data cable has |
| MX and Choc hot-swap on every key, both fitted at once | Combined footprint: MX socket north of the switch centre, Choc socket south (rotated 180°), wired in parallel |
| 3D-printed case, MX and low-profile plates | One tray per half; `plate_mx` (5.0 mm) and `plate_choc` (2.2 mm) |
| McMaster hardware | M2 heat-set inserts and flat-head screws, part numbers in [BOM.md](BOM.md) |
| QMK | Keyboard definition in `firmware/`; see the caveats below |

## Things that differ from what was asked, and why

**Two PCB designs per variant instead of one.** v1 used the same board for both hands. A
column-staggered half is the mirror image of the other, and neither an MX/Choc switch
footprint nor the MCU can be mirrored, so a reversible board would need every footprint on
both sides. With two socket types per key and a QFN MCU that is not practical. The generator
therefore produces a left and a right board: key *positions* are mirrored, the switch
footprints and the controller block are placed un-mirrored.

**Serial, not I²C, on the link.** QMK's split code supports I²C between halves only on AVR.
On the RP2040/RP2350 the split transport is serial. The two link wires therefore run as a
full-duplex UART (PIO driven). They land on GP0/GP1, which are also I2C0 SDA/SCL, and 4.7 kΩ
pull-ups are fitted on both halves, so the hardware does not rule I²C out.

**RP2350 and QMK.** As of November 2026 QMK's `master` and `develop` branches list only the
RP2040 for Raspberry Pi silicon; RP2350 support exists in forks and an open feature request
([qmk/qmk_firmware#25881](https://github.com/qmk/qmk_firmware/issues/25881)). You chose to
keep the RP2350. The QMK definition here is complete apart from the `processor` line, which
is set to `RP2040` so that it parses; an RP2040 build will not run on this board.

## Electrical design

Each board has a KiCad schematic beside it (`pcb/out/<variant>_<hand>/*.kicad_sch`, PDF in
`pcb/fab/`), and the connection list is also in [NETLIST.md](NETLIST.md).

![schematic](img/schematic_60_left.png)

The circuit is defined once, in `pcb/circuit.py`. `pcb/generate_pcb.py` builds the board from
it and `tools/gen_schematic.py` draws the schematic from it, using KiCad's stock library
symbols with one net label per pin. Three checks then run on every export:

- **ERC** on the schematic (pin-type conflicts, undriven power pins, unconnected pins): 0 violations.
- **`tools/check_netlist.py`**: the netlist KiCad extracts from the schematic equals the
  board's, part for part and pad for pad.
- **KiCad's schematic-parity check** in DRC: 0 issues.

What this does and does not buy: the schematic is drawn from the same data as the board, so
these checks catch pin-number, pin-type and library mismatches (they found one real defect —
see "Reference names" below), but they cannot catch a wrong design decision in `circuit.py`.
For that, read the schematic: every label sits next to the library symbol's own pin name.

Five nets carry a `PWR_FLAG` in the schematic (`GND`, `VBUS`, `+5V`, `+1V1`, `VREG_AVDD`).
Each feeds a power-input pin only through a passive part — connector, fuse, diode, inductor
or the 33 Ω filter resistor — so ERC needs to be told it is driven.

### Reference names

Matrix parts are `Krc` (switch position) and `DKrc` (its diode), with `r` the matrix row and
`c` the matrix column, both from 0. They were first named `SWrc` / `Drc`, but KiCad compares
the numeric part of a reference as a number, so `D01` and `D1`, `SW01` and `SW1`, `SW02` and
`SW2` were the same part to it. The netlist comparison caught this.

### Key matrix

`COLn — switch — diode anode ▸ cathode — ROWm` (QMK `COL2ROW`), one 1N4148W per key.

Rows are numbered from the top; the bottom/thumb row is the last row. In the bottom row the
four straight keys use the column they sit under (2–5) and the two fanned thumb keys use
columns 1 and 0.

The block that holds the MCU is identical on both boards and is not mirrored, so the keys
are on opposite sides of the chip on the two halves. Each half therefore uses the GPIOs on
the side of the chip that faces its keys:

| | Rows 0–4 | Columns 0 (outer) – 5 (inner) |
|---|---|---|
| Left half | GP25, GP26, GP27, GP28, GP29 | GP19, GP20, GP21, GP22, GP23, GP24 |
| Right half | GP4, GP5, GP6, GP7, GP8 | GP9, GP10, GP11, GP12, GP13, GP14 |

QMK handles this with `split.matrix_pins.right`. The 48-key boards do not use the last row pin.

### The combined hot-swap footprint

`pcb/split_print_v2.pretty/SW_MX_Choc_Hotswap.kicad_mod`, top-view coordinates in mm from
the switch centre (y down):

| Feature | Position | Size |
|---|---|---|
| Centre post hole | (0, 0) | 4.0 (MX needs 4.0, Choc 3.4) |
| Side post holes | (±5.35, 0) | 2.3 — spans both the MX 5-pin pegs at ±5.08 and the Choc posts at ±5.5 |
| MX socket holes | (−3.81, −2.54), (2.54, −5.08) | 3.0 |
| MX socket pads | (−7.56, −2.54), (6.29, −5.08) | 2.55 × 2.5 |
| Choc socket holes | (0, 5.95), (−5, 3.75) | 3.0 |
| Choc socket pads | (−8.275, 3.75), (3.275, 5.95) | 2.6 × 2.6 |

With both in their usual orientation the MX and Choc pin holes overlap, which is why the Choc
socket is turned 180° (pins toward the user). Socket coordinates were checked against the
`keyswitches.pretty` reference footprints. The left pads of the two sockets are one net (the
column) and the right pads the other (to the diode). Because the side-post hole is shared and
slightly oversize, the switches are located by the plate, as on any plate-mount board.

Each key carries three scripted bottom-layer tracks (left pads together, right pads together,
right pads to the diode). Column trunks run on the top layer at 7.6 mm left of each switch
centre and row trunks on the bottom layer 9.2 mm below it — the only straight corridors that
miss every switch hole.

### Controller

- **MCU:** RP2350A. IOVDD, QSPI_IOVDD, USB_OTP_VDD, ADC_AVDD and VREG_VIN on 3.3 V; 100 nF
  at each supply pin group; exposed pad to ground through five vias.
- **Flash:** W25Q128JV on the QSPI pins. BOOT button pulls QSPI_SS low through 1 kΩ.
- **Clock:** ABM8-272-T3 12 MHz, 2 × 15 pF, 1 kΩ in series with XOUT (the values Raspberry Pi specify).
- **Reset:** RUN with 10 kΩ pull-up and a button to ground.
- **USB:** 27 Ω series resistors at the chip, USBLC6-2 at the connector, 5.1 kΩ on CC1 and CC2.
- **SWD:** SWCLK, SWDIO and GND on test pads. **Expansion:** J3 (unpopulated) with GND, 3V3, GP16, GP17.

<a name="core-regulator"></a>
### Core regulator

The RP2350's 1.1 V core supply comes from its on-chip switching regulator, with the
components Raspberry Pi specify: 4.7 µF on VREG_VIN (C6), 3.3 µH Abracon
AOTA-B201610S3R3-101-T (L1), 4.7 µF on the output (C7), and VREG_AVDD fed through 33 Ω with
4.7 µF (R3, C9).

C6 sits directly over pins 47–49 so that PGND and VREG_VIN run straight into its two pads.
On this 2-layer, single-sided layout VREG_LX (pin 48) and VREG_FB (pin 50) cannot then leave
on the bottom layer, so each drops through a via between the pin row and the exposed pad and
continues on the top layer; LX returns to L1 through a second via.

**This is not Raspberry Pi's reference layout**, and their design guide is emphatic that the
regulator is layout-sensitive and that the inductor's orientation matters in their layout.
Treat the regulator as the least certain part of the board. On the first prototype, measure
1.1 V at C7 under load before trusting it; if it is unstable, turning L1 around is the first
thing to try.

### Power and the link port

```
J1 VBUS ──F1 (500 mA PTC)──D1 (Schottky)──┬── +5V ── U3 (AP2112K-3.3) ── +3V3
    │                                     │
    └─ R10 5.1k ─┬─ R11 10k ─ GND         └── J2 VBUS (link)
                 └─ VSENSE (GP3)

J2 D+ (A6+B6) ── U5 ── R13 220 Ω ──┬── GP0 (LINK_A)      J2 CC1/CC2, SBU: not connected
J2 D− (A7+B7) ── U5 ── R14 220 Ω ──┬── GP1 (LINK_B)
                       4.7 kΩ pull-ups to +3V3 on each
```

- The half plugged into the computer feeds +5V out through its LINK port; the other half is
  powered from its LINK port. D1 stops either half back-feeding its own USB port, so it is
  safe to have both halves plugged into computers at once.
- `VSENSE` is high only on the half whose USB port has power; QMK uses it (`USB_VBUS_PIN`)
  to decide which half is the master.
- `HAND` (GP2) is tied to 3.3 V on left boards and to ground on right boards through R12
  (`SPLIT_HAND_PIN`), so both halves run the same firmware.
- The link cable is straight-through, so both halves present the same signal on D+. With a
  full-duplex UART one side must swap TX and RX; QMK's `SERIAL_USART_PIN_SWAP` does that on
  the master.
- The LINK port deliberately has no CC resistors: a charger or computer plugged into it will
  not turn its 5 V on. It is still not a USB port — the master half drives 5 V out of it.

## Mechanical design

### Stack-up (z = 0 at the PCB top face)

```
 MX build                                   Choc build
 +5.0 ┌──────────── plate top ────┐         +2.2 ┌─────────── plate top ───┐
      │ 1.5 mm lip, 14.0 cut-out  │              │ 1.2 mm lip, 13.8 cut-out│
      │ 15.6 mm relief below lip  │              │ 14.8 mm relief below lip│
  0.0 ├──────────── PCB top ──────┤          0.0 ├─────────── PCB top ─────┤
 −1.6 ├──────────── PCB bottom ───┤ ← ledge, bosses and posts support the PCB here
      │ 4.0 mm component space    │   sockets 1.85 mm, USB-C shells 3.3 mm
 −5.6 ├──────────── tray floor ───┤
 −7.6 └──────────── underside ────┘
```

Both plates rest directly on the PCB, so the screws clamp plate, PCB and tray boss together
and the switch-to-PCB distance is set by the plate thickness: 5.0 mm for MX and 2.2 mm for
Choc, the dimensions those switches are designed around. Nothing is mounted on the top of
the PCB, so the plates need only a 0.8 mm pocket over each USB-C connector's through-hole legs.

- **Tray:** 2.4 mm wall, 2.0 mm floor, 0.4 mm gap around the PCB. The PCB sits on a 1.2 mm
  ledge all round, six 6 mm bosses and two or four 3 mm posts in the key field. Two 13 mm
  openings in the back wall take the USB-C plugs (the receptacles overhang the PCB edge by
  1.05 mm), and two 3.5 mm holes in the floor reach RESET and BOOT.
- **Fasteners:** six M2 screws per half pass through the plate and PCB (2.4 mm holes) into
  heat-set inserts. M2 × 10 with the MX plate and M2 × 8 with the Choc plate both engage the
  full 2.9 mm of the insert.
- **Overall:** 169.5 × 124.2 mm (60-key) or 169.5 × 105.1 mm (48-key); 12.6 mm tall with the
  MX plate and 9.8 mm with the Choc plate, before switches.

## How the PCBs are produced

1. `layout/gen_layout.py` computes key positions, the outline and hole positions.
2. `pcb/generate_pcb.py build` places every footprint with KiCad's Python API, assigns nets
   from `circuit.py`, and draws the per-key tracks, the row and column trunks and the
   regulator escape.
3. Freerouting 1.9.0 routes the rest (the controller block and the runs from the trunks to the MCU).
4. `generate_pcb.py finish` imports the routes and pours ground on both layers.
   `tools/patch_route.py` completes any connection the autorouter left open (0–1 per board).
5. `pcb/export.sh` generates the schematic, runs ERC, the netlist comparison and DRC with
   schematic parity, and exports the fabrication files.

## Known risks and what has not been verified

Verified: KiCad DRC on all four boards (0 violations, 0 unconnected, 0 schematic-parity
issues, with 0.15 mm clearance, 0.3 mm minimum drill, 0.3 mm copper-to-edge); KiCad ERC on
all four schematics (0 violations); schematic netlist identical to the board's; the case against the placed parts
(`tools/check_fit.py`: bosses, posts, ledge, USB openings, button holes, plate cut-outs); the
RP2350A pinout against KiCad's symbol library; the socket footprint coordinates against a
reference library; the QMK definition parses and renders the right layout.

Not verified, roughly in order of concern:

1. **Nothing has been built.** No board has been fabricated and no part printed.
2. **QMK on the RP2350** is not available upstream (above). Until it is, the board has no
   mainline QMK firmware.
3. **The firmware was not compiled.** The local ARM toolchain is broken (a missing Homebrew
   `libisl` library; the `qmk` command's Python is also missing), so `qmk compile` could not
   run. The definition loads cleanly in `qmk info`.
4. **Core regulator layout** differs from the reference (above).
5. **The schematic is generated, not independently drawn.** ERC, the netlist comparison and
   KiCad's parity check all pass, but all three rest on `pcb/circuit.py`. A wrong connection
   chosen there would pass every check. Read the schematic PDF against the datasheets
   before ordering.
6. **LCSC part numbers** were entered from memory. **Assembly rotations** need checking in
   the fab's preview.
7. **Autorouted controller area.** It meets the rules but is not tuned: USB D+/D− are short
   but not impedance-controlled, and the rails are thin tracks rather than pours. Fine for a
   12 Mbit/s keyboard; worth a manual pass in KiCad if you want it tidy.
8. **Printed tolerances.** Switch cut-outs are nominal (14.0 / 13.8 mm). Print a small test
   piece of the plate before a full plate.
9. **USB-C plug fit.** The opening is 13.0 × 7.6 mm with the connector mouth about 1.75 mm
   inside the outer wall; cables with unusually fat overmoulds may need the opening enlarged
   (`USB_CUT_W` in `case/case.py`).
10. **Thumb cluster ergonomics** are a first guess; the fan angles and offsets are parameters.
