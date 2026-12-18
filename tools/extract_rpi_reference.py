#!/usr/bin/env python3
"""
Extract the RP2350A "core" layout from Raspberry Pi's Minimal design and mirror it
for this board, where every part sits on the BOTTOM of the PCB.

    curl -LO https://datasheets.raspberrypi.com/rp2350/Minimal-KiCAD.zip && unzip Minimal-KiCAD.zip
    $KPY tools/extract_rpi_reference.py RPI-RP2350A-MINIMAL_R4-S1_public/RPI-RP2350A-MINIMAL_R4-S1.kicad_pcb

Writes
  pcb/reference/rp2350a_core.json     parts, tracks, vias and zones around the MCU, in
                                      MCU-relative top-view coordinates, already mirrored
                                      and with layers swapped (their F.Cu -> our B.Cu)
  pcb/split_print_v2.pretty/RPi_*.kicad_mod   the footprints those parts use

Why: Raspberry Pi's hardware design guide says to copy their core-regulator layout and
crystal circuit closely.  A mirror image of a top-side layout is exactly what the same
layout looks like when built on the bottom side, so the copy is pin-for-pin.

The Minimal design is (c) Raspberry Pi Ltd, MIT licence - see pcb/reference/LICENSE-raspberrypi.txt.
Run with KiCad's bundled Python (needs pcbnew).
"""
import json
import os
import sys

import wx
wx.Log.EnableLogging(False)
import pcbnew  # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
T = pcbnew.ToMM

# their reference -> ours
PART_MAP = {
    "C6": "C6", "C7": "C7", "L1": "L1", "R3": "R3", "C9": "C9",          # core regulator
    "C12": "C10", "C17": "C11", "C11": "C12", "C14": "C13", "C13": "C14",  # decoupling, by supply pin
    "C8": "C15", "C15": "C16", "C16": "C17", "C10": "C18", "C18": "C19",
    "X1": "Y1", "R2": "R2", "C3": "C4", "C4": "C5",                       # crystal
    "R7": "R8", "R8": "R7",                                               # USB series resistors
    "U3": "U2",                                                           # QSPI flash
}
NET_MAP = {
    "/XIN": "XIN", "/XOUT": "XOUT", "Net-(C4-Pad1)": "XOUT_R",
    "/VREG_AVDD": "VREG_AVDD", "/VREG_LX": "VREG_LX", "+1V1": "+1V1", "+3V3": "+3V3", "GND": "GND",
    "/QSPI_SD0": "QSPI_SD0", "/QSPI_SD1": "QSPI_SD1", "/QSPI_SD2": "QSPI_SD2", "/QSPI_SD3": "QSPI_SD3",
    "/QSPI_SCLK": "QSPI_SCLK", "/QSPI_SS": "QSPI_SS", "/FLASH_SS": "QSPI_SS",
    "Net-(U1-USB_DP)": "USB_DP", "Net-(U1-USB_DM)": "USB_DM", "/USB_D+": "USB_D+", "/USB_D-": "USB_D-",
    "/RUN": "RUN", "/SWD": "SWDIO", "/SWCLK": "SWCLK",
}
# GPIO escapes: their GPIOn tracks become "GPIO:n"; pcb/circuit.py renames them to whatever
# that GPIO does on our left or right board (and drops the ones a board leaves unused)
for _n in range(30):
    NET_MAP["/GPIO%d" % _n] = "GPIO:%d" % _n
    NET_MAP["/GPIO%d_ADC%d" % (_n, _n - 26)] = "GPIO:%d" % _n
# which of their copper to copy (their coordinates, relative to U1)
CORE = (-9.2, -10.5, 9.2, 15.0)                        # everything for the mapped nets inside this box
WHOLE_NETS = {"/QSPI_SD0", "/QSPI_SD1", "/QSPI_SD2", "/QSPI_SD3", "/QSPI_SCLK"}   # MCU <-> flash, complete
PARTIAL = {                                            # net: extra box the copied segments must lie in
    "/QSPI_SS": (-12.5, -16.6, 0, 0),                  # up to where it meets our BOOT resistor R4
    "/USB_D+": (-1.2, -12.4, 0, 0), "/USB_D-": (-1.2, -12.4, 0, 0),   # chip side of the USB lines only
    "/RUN": (-3.2, 0, 3.2, 8), "/SWD": (-3.2, 0, 3.2, 8), "/SWCLK": (-3.2, 0, 3.2, 8),   # pin escapes
}
SKIP_NETS_IN_CORE = {"/RUN", "/SWD", "/SWCLK", "/USB_D+", "/USB_D-", "/QSPI_SS", "/FLASH_SS"}


def inside(box, *pts):
    return all(box[0] <= x <= box[2] and box[1] <= y <= box[3] for x, y in pts)


def main(path):
    b = pcbnew.LoadBoard(path)
    fps = {f.GetReference(): f for f in b.GetFootprints()}
    u = fps["U1"]
    ux, uy = T(u.GetPosition().x), T(u.GetPosition().y)
    rel = lambda p: (round(T(p.x) - ux, 4), round(T(p.y) - uy, 4))          # noqa: E731
    mir = lambda p: (-p[0], p[1])                                          # noqa: E731
    out = {"source": os.path.basename(path), "parts": {}, "tracks": [], "vias": [], "zones": []}

    # parts: our ref -> footprint + where each (mapped) net's pad must land
    os.makedirs(os.path.join(ROOT, "pcb", "split_print_v2.pretty"), exist_ok=True)
    saved = set()
    for theirs, ours in PART_MAP.items():
        f = fps[theirs]
        name = "RPi_" + str(f.GetFPID().GetLibItemName())
        pads = {}
        for p in f.Pads():
            n = NET_MAP.get(p.GetNetname())
            if n:
                pads.setdefault(n, mir(rel(p.GetPosition())))
        out["parts"][ours] = {"footprint": name, "at": mir(rel(f.GetPosition())), "pads": pads}
        if name not in saved:
            fp = pcbnew.FOOTPRINT(f)
            fp.SetPosition(pcbnew.VECTOR2I(0, 0))
            fp.SetOrientationDegrees(0)
            fp.SetReference("REF**")
            fp.SetValue(name)
            fp.SetFPID(pcbnew.LIB_ID("split_print_v2", name))
            for p in fp.Pads():
                p.SetNetCode(0)
            dst = os.path.join(ROOT, "pcb", "split_print_v2.pretty")
            pcbnew.FootprintSave(dst, fp)
            saved.add(name)

    # tracks and vias
    swap = {pcbnew.F_Cu: "B.Cu", pcbnew.B_Cu: "F.Cu"}
    for t in b.GetTracks():
        net = t.GetNetname()
        if net not in NET_MAP:
            continue
        if t.Type() == pcbnew.PCB_VIA_T:
            p = rel(t.GetPosition())
            if net not in SKIP_NETS_IN_CORE and inside(CORE, p):
                out["vias"].append([*mir(p), round(T(t.GetWidth(pcbnew.F_Cu)), 3), round(T(t.GetDrill()), 3), NET_MAP[net]])
            continue
        a, c = rel(t.GetStart()), rel(t.GetEnd())
        keep = (net in WHOLE_NETS
                or (net in PARTIAL and inside(_box(PARTIAL[net]), a, c))
                or (net not in SKIP_NETS_IN_CORE and inside(CORE, a, c)))
        if keep and t.GetLayer() in swap:
            out["tracks"].append([*mir(a), *mir(c), round(T(t.GetWidth()), 3), swap[t.GetLayer()], NET_MAP[net]])

    # small local zones (the regulator copper, the supply rings under the chip, crystal ground)
    for z in b.Zones():
        net = z.GetNetname()
        bb = z.GetBoundingBox()
        if net not in NET_MAP or T(bb.GetWidth()) > 12 or z.GetLayer() not in swap:
            continue
        o = z.Outline().Outline(0)
        pts = [mir(rel(o.CPoint(i))) for i in range(o.PointCount())]
        if not inside(CORE, *pts):
            continue
        out["zones"].append({"net": NET_MAP[net], "layer": swap[z.GetLayer()], "priority": z.GetAssignedPriority(),
                             "clearance": round(T(z.GetLocalClearance() or 0), 3), "min_width": round(T(z.GetMinThickness()), 3),
                             "pad_connection": int(z.GetPadConnection()), "points": pts[::-1]})
    dst = os.path.join(ROOT, "pcb", "reference")
    os.makedirs(dst, exist_ok=True)
    json.dump(out, open(os.path.join(dst, "rp2350a_core.json"), "w"), indent=1)
    lic = os.path.join(os.path.dirname(path), "LICENSE.txt")
    if os.path.exists(lic):
        open(os.path.join(dst, "LICENSE-raspberrypi.txt"), "w").write(open(lic).read())
    print("parts %d  tracks %d  vias %d  zones %d  footprints %s" % (
        len(out["parts"]), len(out["tracks"]), len(out["vias"]), len(out["zones"]), sorted(saved)))


def _box(b):
    """PARTIAL boxes: (x0, y0, x1, y1) with 0 meaning 'no limit on this side'."""
    x0, y0, x1, y1 = b
    return (x0 if x0 else -1e9, y0 if y0 else -1e9, x1 if x1 else 1e9, y1 if y1 else 1e9)


if __name__ == "__main__":
    main(sys.argv[1])
