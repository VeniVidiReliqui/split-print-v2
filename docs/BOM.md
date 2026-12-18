# split-print v2 — bill of materials

Quantities are for **one complete keyboard** (two halves) unless a column says otherwise.

## 1. PCBs

| Qty | Item | Notes |
|---|---|---|
| 1 | Left PCB, assembled | `pcb/fab/<variant>_left/` — 2-layer, 1.6 mm |
| 1 | Right PCB, assembled | `pcb/fab/<variant>_right/` |

Fabs have minimum quantities (typically 5 boards, 2 of them assembled), so expect spares.

## 2. Factory-assembled parts (bottom side)

These are in `pcb/fab/<variant>_<hand>/*_bom_jlcpcb.csv`, which is what you upload. Listed
here per **board**; double for a keyboard.

| Qty / board | Ref | Part | Package | LCSC # ¹ |
|---|---|---|---|---|
| 1 | U1 | Raspberry Pi RP2350A | QFN-60 7×7 | C42411118 |
| 1 | U2 | Winbond W25Q128JVSIQ, 16 MB QSPI flash | SOIC-8 208 mil | C97521 |
| 1 | U3 | AP2112K-3.3, 3.3 V LDO | SOT-23-5 | C51118 |
| 2 | U4, U5 | USBLC6-2SC6 ESD protection | SOT-23-6 | C7519 |
| 1 | Q1 | AO3401A P-channel MOSFET (LINK power switch) | SOT-23 | C15127 ² |
| 1 | Q2 | 2N7002 N-channel MOSFET (Q1 gate driver) | SOT-23 | C8545 ² |
| 1 | Y1 | Abracon ABM8-272-T3, 12 MHz | 3225 | C20625731 |
| 1 | L1 | Abracon AOTA-B201610S3R3-101-T, 3.3 µH (polarised: dot to pad 1, the +1V1 end) | 2016 | C42411119 |
| 2 | J1, J2 | USB-C receptacle, 16-pin, HRO TYPE-C-31-M-12 | SMD | C165948 |
| 2 | SW1, SW2 | Tactile switch XKB TS-1187A-B-A-B | 5.1 × 5.1 | C318884 |
| 1 | F1 | Littelfuse 1206L050YR resettable fuse, 500 mA hold / 1 A trip | 1206 | C163512 |
| 1 | D1 | B5819W Schottky | SOD-123 | C8598 |
| 30 / 24 | DK00… | 1N4148W switching diode (one per key) | SOD-123 | C81598 |
| 11 | C3, C10–C19 | 100 nF X7R | 0402 | C1525 |
| 3 | C6, C7, C9 | 4.7 µF X5R 6.3 V | 0402 | C23733 |
| 2 | C4, C5 | 15 pF C0G | 0402 | C1548 |
| 2 | C1, C2 | 10 µF X5R 16 V | 0805 | C15850 |
| 2 | R7, R8 | 27 Ω | 0402 | C25100 |
| 1 | R3 | 33 Ω | 0402 | C25105 |
| 2 | R13, R14 | 220 Ω 1 % | 0402 | C25091 |
| 4 | R2, R4, R10, R21 | 1 kΩ 1 % | 0402 | C11702 |
| 1 | R11 | 2 kΩ 1 % | 0402 | C4109 ² |
| 3 | R15, R16, R20 | 4.7 kΩ 1 % | 0402 | C25900 |
| 3 | R5, R6, R19 | 5.1 kΩ 1 % | 0402 | C25905 |
| 2 | R1, R12 | 10 kΩ 1 % | 0402 | C25744 |
| 2 | R17, R18 | 100 kΩ 1 % | 0402 | C25741 ² |

¹ A design review checked the original 18 LCSC numbers against the catalogue. Sixteen
matched their parts. The fuse was wrong (it pointed to a 1.5 A part) and has been replaced.
The 27 Ω and 33 Ω parts are 5 % rather than 1 %, which does not matter here.
² Added with the LINK power switch and checked against the LCSC catalogue on 2026-11-26.
All four match: C15127 = AOS AO3401A, C8545 = JSCJ 2N7002, C4109 = UNI-ROYAL
0402WGF2001TCE (2 kΩ 1 %), C25741 = UNI-ROYAL 0402WGF1003TCE (100 kΩ 1 %). The fuse,
C163512 = Littelfuse 1206L050YR (500 mA hold / 1 A trip, 6 V), was rechecked at the same time.

Not fitted: `J3` (four wire pads: GND, 3V3, GP16, GP17 — e.g. for an I²C OLED; solder wires,
a pin header would hit the plate), `TP1–TP3` (SWD test pads).

## 3. Parts you solder

| 60-key | 48-key | Item | Part number |
|---|---|---|---|
| 60 | 48 | Kailh hot-swap socket for MX switches | Kailh **CPG151101S11** |
| 60 | 48 | Kailh hot-swap socket for Choc v1 switches | Kailh **CPG135001S30** |

Fit both kinds to switch freely between switch families, or only the kind you will use.

## 4. Switches and keycaps

| 60-key | 48-key | Item |
|---|---|---|
| 60 | 48 | Cherry-MX-compatible switches — 3-pin, or 5-pin with the two plastic side pegs clipped off — **or** Kailh Choc v1 (PG1350) switches |
| 60 | 48 | 1u keycaps to match (MX-stem or Choc-stem) |

All keys are 1u on a 19.05 mm grid. Choc keycaps are smaller than that grid, so a Choc build
has slightly wider gaps between caps than a Choc-spaced board. Kailh Choc **v2** switches
have a different centre post and are not supported.

## 5. Case hardware — McMaster-Carr

| Qty | McMaster # | Item | Used for |
|---|---|---|---|
| 10 | **94180A307** | Tapered heat-set insert for plastic, brass, M2 × 0.4, 2.9 mm long (pack of 100) | 5 per tray |
| 10 | **92125A056** | 18-8 stainless hex-drive flat-head screw, M2 × 0.4, **10 mm** | MX plate |
| 10 | **92125A054** | 18-8 stainless hex-drive flat-head screw, M2 × 0.4, **8 mm** | Choc plate |
| 8 | — | Adhesive rubber bumper feet, about 8–10 mm diameter, 2–3 mm tall | 4 per tray |

Buy the screw length for the plate you are fitting (both if you intend to swap). The screws
take a 1.3 mm hex key. The insert number was confirmed against McMaster's table; the two
screw numbers were confirmed only through a distributor cross-reference, so check the
length on McMaster's page when you add them to the cart. No bumper part number is given —
pick any that suits your desk.

## 6. Printed parts

| Qty | File (`case/out/`) |
|---|---|
| 1 | `tray_<variant>_left.stl` |
| 1 | `tray_<variant>_right.stl` |
| 1 + 1 | `plate_mx_<variant>_left/right.stl` **or** `plate_choc_<variant>_left/right.stl` |

Solid volume of a full set (two trays + two plates): about 190 cm³ for 60-key with MX
plates, 136 cm³ for 60-key with Choc plates, and 162 / 116 cm³ for the 48-key. Actual
filament use is lower with normal infill.

## 7. Cables

| Qty | Item |
|---|---|
| 1 | USB-C cable to the computer (USB-C or USB-A at the far end) |
| 1 | USB-C to USB-C cable for the link — any cable that carries USB 2.0 data (all but a few charge-only cables do) |
