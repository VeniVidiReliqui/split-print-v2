# split-print v2 — design notes

## Requirements and how each is met

| Requirement | Design |
|---|---|
| Split, column-staggered, Lily58 / Sofle / Corne style | 6 columns with Corne-style stagger (0, 0, 4.75, 7.125, 4.75, 2.375 mm). Every row, including the bottom one, is six keys in line with the columns; there is no thumb cluster |
| 60-key and 48-key variants | 5 or 4 rows of 6; one parameter (`rows`) in `layout/layout.py` |
| RP2350 MCU | RP2350A (QFN-60) on each half with 16 MB flash, following Raspberry Pi's minimal reference circuit |
| USB-C to the computer | J1, with CC pull-downs, ESD protection, fuse |
| USB-C between halves on 4 universal pins | J2: VBUS, GND, D+ and D− — the four conductors every USB-C data cable has |
| MX and Choc hot-swap on every key, both fitted at once | Combined footprint: MX socket north of the switch centre, Choc socket south (rotated 180°), wired in parallel |
| 3D-printed case, MX and low-profile plates | One tray per half; `plate_mx` (5.0 mm) and `plate_choc` (2.2 mm) |
| McMaster hardware | M2 heat-set inserts and flat-head screws, part numbers in [BOM.md](BOM.md) |
| QMK | Keyboard definition in `firmware/`; see the caveats below |

## Things that differ from what was asked, and why

**Layout revision.** The first draft had a six-key bottom row with two fanned thumb keys and
a 40 mm-wide controller area. The thumb keys were out of comfortable reach, so the bottom row
is now six ordinary keys in line with the columns, and the controller sits in a 28 mm strip
beside the inner column with the two USB-C ports 15 mm apart. The board is a plain rounded
rectangle and went from 163.9 × 118.6 mm to 146.0 × 106.8 mm (60-key), about 20 % less area.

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

Rows are numbered from the top and columns from the outer edge; every key's matrix position
is its physical row and column.

The block that holds the MCU is identical on both boards and is not mirrored, so the keys
are on opposite sides of the chip on the two halves. Each half therefore uses the GPIOs on
the side of the chip that faces its keys:

| | Rows 0–4 | Columns 0 (outer) – 5 (inner) |
|---|---|---|
| Left half | GP25, GP26, GP27, GP28, GP18 | GP19, GP20, GP21, GP22, GP23, GP24 |
| Right half | GP4, GP5, GP6, GP7, GP8 | GP9, GP10, GP11, GP12, GP13, GP14 |

QMK handles this with `split.matrix_pins.right`. The 48-key boards do not use the last row pin.
The left half's ROW4 is on GP18 so that GP29, an ADC input, is free on both halves for the
LINK port's CC sense (below).

### The combined hot-swap footprint

`pcb/split_print_v2.pretty/SW_MX_Choc_Hotswap.kicad_mod`, top-view coordinates in mm from
the switch centre (y down):

| Feature | Position | Size |
|---|---|---|
| Centre post hole | (0, 0) | 4.0 (MX needs 4.0, Choc 3.4) |
| Side post holes | (±5.5, 0) | 1.9 — Choc v1 posts |
| MX socket holes | (−3.81, −2.54), (2.54, −5.08) | 3.0 |
| MX socket pads | (−7.56, −2.54), (6.29, −5.08) | 2.55 × 2.5 |
| Choc socket holes | (0, 5.95), (−5, 3.75) | 3.0 |
| Choc socket pads | (−8.275, 3.75), (3.275, 5.95) | 2.6 × 2.6 |

With both in their usual orientation the MX and Choc pin holes overlap, which is why the Choc
socket is turned 180° (pins toward the user). Socket coordinates were checked against the
`keyswitches.pretty` reference footprints. The left pads of the two sockets are one net (the
column) and the right pads the other (to the diode). The switches are located by the plate,
as on any plate-mount board.

There are no holes for the two plastic side pegs of 5-pin MX switches (at ±5.08 mm). A hole
there would leave only about 0.3 mm of board between it and the MX socket's left hole, below
what fabs reliably drill. Use 3-pin (plate-mount) MX switches, or clip the two side pegs off
5-pin ones; the plate holds the switch either way. The Choc post holes leave 0.6 mm.

Each key carries three scripted bottom-layer tracks (left pads together, right pads together,
right pads to the diode) and a ground via in its free corner that ties the two ground pours
together. Column trunks run on the top layer at 7.6 mm left of each switch
centre and row trunks on the bottom layer 9.2 mm below it — the only straight corridors that
miss every switch hole.

### Controller

- **MCU:** RP2350A. IOVDD, QSPI_IOVDD, USB_OTP_VDD, ADC_AVDD and VREG_VIN on 3.3 V; 100 nF
  at each supply pin group. The exposed pad goes to ground through five 0.3 mm vias placed in
  a cross-shaped band that the footprint (`RP2350A_QFN-60_SplitPaste`) keeps free of solder
  paste, so solder is not drawn down the open holes during reflow.
- **Flash:** W25Q128JV on the QSPI pins, beside the MCU, with its 100 nF next to VCC.
  BOOT button pulls QSPI_SS low through 1 kΩ (R4, at the flash end of the line).
- **Clock:** ABM8-272-T3 12 MHz, 2 × 15 pF, 1 kΩ in series with XOUT (the values Raspberry Pi specify).
- **Reset:** RUN with 10 kΩ pull-up and a button to ground.
- **USB:** 27 Ω series resistors at the chip, USBLC6-2 at the connector, 5.1 kΩ on CC1 and CC2.
  No tracks or vias run under either USB-C receptacle's metal shell (rule areas).
- **SWD:** SWCLK, SWDIO and GND on test pads. **Expansion:** J3 — four wire pads (GND, 3V3,
  GP16, GP17). Solder wires, not a pin header: a header's pins would hit the plate.

### The MCU core is Raspberry Pi's layout

Everything within about 9 mm of the RP2350A was copied from Raspberry Pi's RP2350A
Minimal design (KiCad files, MIT licence, `pcb/reference/LICENSE-raspberrypi.txt`):
- the core regulator (below);
- all ten 100 nF decoupling capacitors, and the 3.3 V and 1.1 V supply rings under the
  chip that feed them;
- the crystal, its load capacitors and series resistor;
- the 27 Ω USB resistors;
- the flash and its quad-SPI tracks;
- the escapes for RUN, SWDIO and SWCLK.

The reference has its parts on the top side and ours are on the bottom, and a mirror image of
a top-side layout is exactly what that layout looks like built on the bottom. So the copy is
pin-for-pin: `tools/extract_rpi_reference.py` mirrors the reference's footprints, tracks, vias
and zones into `pcb/reference/rp2350a_core.json`, and the generator places them and locks
them. The autorouter is told the copied zones are fixed copper it may not cross.

The reference's GPIO escapes (the short tracks that lead each GPIO out between the decoupling
capacitors) are copied too, renamed to whatever that GPIO does on our left or right board.
GPIOs a board leaves unused lose their escapes.

Results on the routed boards:
- **Switching node:** no vias.
- **USB:** D+ and D− run about 4 mm from the chip to their 27 Ω resistors, with no vias.
- **Crystal:** XIN is 10.9 mm and XOUT 3 mm, as in the reference.
- **Flash:** the quad-SPI lines are 11–13 mm, and its 100 nF sits 1.6 mm from VCC.

![MCU core](img/mcu_core_60_left.png)

<a name="core-regulator"></a>
### Core regulator

The RP2350's 1.1 V core supply comes from its on-chip switching regulator, with the
components and layout Raspberry Pi specify: 4.7 µF on VREG_VIN (C6), 3.3 µH Abracon
AOTA-B201610S3R3-101-T (L1), 4.7 µF on the output (C7), and VREG_AVDD fed through 33 Ω with
4.7 µF (R3, C9).

As in the reference:
- **C6** sits directly over pins 47–49.
- **The switching node (VREG_LX, pin 48)** runs straight out between C6's pads and then
  between C7's, as one copper area on one layer with no vias, to L1.
- **C7** sits directly behind C6, and both capacitors' grounds join the regulator's power
  ground (VREG_PGND, pin 47) through copper, not vias.
- **The feedback line (VREG_FB, pin 50)** leaves on the far side of C6 from the switching
  node and senses the output at C7.

C6 and C7 use the reference's narrow-pad 0402 footprint, which leaves room for the switching
node between their pads.

**L1 orientation.** L1 is polarised: Raspberry Pi had Abracon make this part with a dot so it
can be fitted the right way round. The footprint (copied from the reference) marks pad 1, the
**+1V1 end**, with a dot on the silkscreen. When ordering assembly, check in the fab's
placement preview that L1's dot sits on that marked pad, and add the order note "L1
(C42411119): component dot to pad 1 / silkscreen dot (+1V1 side)".

### LINK port power

The LINK port must give the other half 5 V, but must never push 5 V into a charger, phone or
computer that someone plugs into it by mistake. USB-C's own convention handles this: a power
*source* turns its 5 V on only after it sees a *sink* pull the CC line down through 5.1 kΩ.
Each half implements that:

```
+5V ──┬── Q1 AO3401A (P-FET, source) ──── LINK_VBUS ── J2 VBUS
      R17 100k     gate ── LINK_GATE ── Q2 2N7002 ── GND     (Q2 gate: GP15 LINK_PWR_EN, R18 100k to GND)

J2 CC1+CC2 ── LINK_CC ──┬── R19 5.1k ── GND          "a sink is here" (always present)
                        ├── R20 4.7k ── VSENSE        pull-up, live only when this half has a host
                        └── R21 1k ── GP29 (ADC)      CC sense
```

- **Unpowered half.** Q1's body diode lets the half receive power through LINK before its
  firmware runs, and its 5.1 kΩ on CC marks it as a sink.
- **Half with a host.** It pulls CC up from VSENSE (3.3 V when a host is attached, 0 V
  otherwise). The firmware (`firmware/split_print_v2/split_print_v2.c`) turns Q1 on only
  when the CC voltage shows a sink at the far end.

| Far end of the LINK cable | CC voltage at a half with a host | LINK 5 V |
|---|---|---|
| The other half (sink) | about 0.85 V | on |
| A phone or laptop acting as a sink | about 1.1 V | on (default USB power, limited by F1) |
| Nothing | about 1.6 V | off |
| A charger or computer (source) | 1.7 V or more | **off** |
| Both halves have a host | about 1.6 V on both | off on both (each runs from its own host) |

A half without a host turns its own Q1 on once it has booted, which removes the body-diode
drop. The threshold is 1.3 V. R10/R11 (the VSENSE divider) are now 1 kΩ / 2 kΩ, so VSENSE
stays at about 3.1 V under the extra CC load, and so the B5819W's small reverse leakage
cannot make an unplugged half's VSENSE look high.

### Power and the link port

```
J1 VBUS ──F1 (500 mA PTC)──D1 (Schottky)──┬── +5V ── U3 (AP2112K-3.3) ── +3V3
    │                                     │
    └─ R10 1k ─┬─ R11 2k ─ GND            └── Q1 ── LINK_VBUS ── J2 VBUS (see "LINK port power")
               └─ VSENSE (GP3)

J2 D+ (A6+B6) ── U5 ── R13 220 Ω ──┬── GP0 (LINK_A)      J2 SBU: not connected
J2 D− (A7+B7) ── U5 ── R14 220 Ω ──┬── GP1 (LINK_B)
                       4.7 kΩ pull-ups to +3V3 on each
```

- The half plugged into the computer feeds +5V out through its LINK port; the other half is
  powered from its LINK port. D1 stops either half back-feeding its own USB port, so it is
  safe to have both halves plugged into computers at once (the split link then does not
  work: both halves are masters).
- `VSENSE` is high only on the half whose USB port has power; QMK uses it (`USB_VBUS_PIN`)
  to decide which half is the master.
- `HAND` (GP2) is tied to 3.3 V on left boards and to ground on right boards through R12
  (`SPLIT_HAND_PIN`), so both halves run the same firmware.
- The link cable is straight-through, so both halves present the same signal on D+. With a
  full-duplex UART one side must swap TX and RX; QMK's `SERIAL_USART_PIN_SWAP` does that on
  the master.
- The LINK port is still not a USB port: its data lines are a serial link, not USB.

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

- **Tray:** 2.4 mm wall, 2.0 mm floor, 0.4 mm gap around the PCB. The PCB sits on a 1.0 mm
  ledge all round, five 6 mm bosses and four 3 mm posts in the key field. Two 12.4 mm
  openings in the back wall take the USB-C plugs (the receptacles overhang the PCB edge by
  1.05 mm), and two 3.5 mm holes in the floor reach RESET and BOOT.
- **Fasteners:** five M2 screws per half pass through the plate and PCB (2.4 mm holes) into
  heat-set inserts. M2 × 10 with the MX plate and M2 × 8 with the Choc plate both engage the
  full 2.9 mm of the insert.
- **Overall:** 151.6 × 112.4 mm (60-key) or 151.6 × 93.3 mm (48-key); 12.6 mm tall with the
  MX plate and 9.8 mm with the Choc plate, before switches.

## How the PCBs are produced

1. `layout/gen_layout.py` computes key positions, the outline and hole positions.
2. `pcb/generate_pcb.py build` places every footprint with KiCad's Python API, assigns nets
   from `circuit.py`, draws the per-key tracks and the row and column trunks, and adds the
   locked copy of Raspberry Pi's MCU core layout.
3. Freerouting 1.9.0 routes the rest (the controller block and the runs from the trunks to the MCU).
4. `generate_pcb.py finish` imports the routes and pours ground on both layers;
   `generate_pcb.py widen` then gives every autorouted power track its net-class width
   (0.3 mm for 5 V, 0.25 mm for the 3.3 V and 1.1 V rails), except where that would break a
   clearance rule.
   `tools/patch_route.py` completes a connection the autorouter left open, where it can. If one
   is still open, `build.sh` autoroutes again with the nets in a different order; one of the
   four boards (48-key right) needed that.
5. `pcb/export.sh` generates the schematic, runs ERC, the netlist comparison and DRC with
   schematic parity, and exports the fabrication files.

## Known risks and what has not been verified

Verified: KiCad DRC on all four boards (0 violations, 0 unconnected, 0 schematic-parity
issues, 0 footprint errors, with 0.15 mm clearance, 0.3 mm minimum drill, 0.3 mm
copper-to-edge); KiCad ERC on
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
4. **LINK power switching** depends on the firmware's ADC reading. The threshold assumes
   `analogReadPin()` returns 10-bit values; check that on the RP2350 QMK fork you use.
5. **The schematic is generated, not independently drawn.** ERC, the netlist comparison and
   KiCad's parity check all pass, but all three rest on `pcb/circuit.py`. A wrong connection
   chosen there would pass every check. Read the schematic PDF against the datasheets
   before ordering.
6. **LCSC part numbers** were entered from memory. **Assembly rotations** need checking in
   the fab's preview.
7. **Autorouted controller area outside the copied core.** It meets the rules but is not tuned.
   About 50–60 mm per board of the 5 V class stays at 0.2 mm, where widening to 0.3 mm would
   break clearance. At the fused 500 mA, 1 oz copper that width is well within rating, but a
   manual pass in KiCad would tidy it.
8. **Printed tolerances.** Switch cut-outs are nominal (14.0 / 13.8 mm). Print a small test
   piece of the plate before a full plate.
9. **USB-C plug fit.** The two ports are 15 mm apart and each opening is 12.4 × 7.6 mm with the connector mouth about 1.75 mm
   inside the outer wall; cables with unusually fat overmoulds may need the opening enlarged
   (`USB_CUT_W` in `case/case.py`).
10. **Five screws per half, none at the outer bottom corner.** The plate is held there only
    by the perimeter; if the Choc plate (2.2 mm) lifts at that corner, add a hole in
    `holes_left()` — it needs a strip of free board, which means widening the edge margin.
