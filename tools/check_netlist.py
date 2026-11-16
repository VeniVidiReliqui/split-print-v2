#!/usr/bin/env python3
"""
Prove that the schematic and the PCB describe the same circuit.

    $KPY tools/check_netlist.py schematic_netlist.net board.kicad_pcb       (KiCad's python, for pcbnew)

Compares, for every part: reference, value and footprint; and for every pad: the net.
The netlist comes from `kicad-cli sch export netlist --format kicadsexpr`.
"""
import os, sys
import wx
wx.Log.EnableLogging(False)
import pcbnew
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gen_schematic import parse, find

net = parse(open(sys.argv[1]).read())
board = pcbnew.LoadBoard(sys.argv[2])
one = lambda e, k: str(find(e, k)[0][1])
sch_parts = {one(c, "ref"): (one(c, "value"), one(c, "footprint")) for c in find(find(net, "components")[0], "comp")}
sch_pins = {}
for n in find(find(net, "nets")[0], "net"):
    name = one(n, "name")
    for node in find(n, "node"):
        sch_pins[(one(node, "ref"), one(node, "pin"))] = "" if name.startswith("unconnected-") else name
pcb_parts, pcb_pins = {}, {}
for fp in board.GetFootprints():
    ref = fp.GetReference()
    pcb_parts[ref] = (fp.GetValue(), "%s:%s" % (fp.GetFPID().GetLibNickname(), fp.GetFPID().GetLibItemName()))
    for p in fp.Pads():
        if p.GetNumber():
            name = p.GetNetname()
            pcb_pins.setdefault((ref, p.GetNumber()), set()).add("" if name.startswith("unconnected-") else name)
errs = []
for ref in sorted(set(sch_parts) | set(pcb_parts)):
    if ref not in pcb_parts:
        errs.append("%s is in the schematic but not on the PCB" % ref)
    elif ref not in sch_parts:
        errs.append("%s is on the PCB but not in the schematic" % ref)
    elif sch_parts[ref] != pcb_parts[ref]:
        errs.append("%s differs: schematic %s, PCB %s" % (ref, sch_parts[ref], pcb_parts[ref]))
for key in sorted(set(sch_pins) | set(pcb_pins)):
    s, p = sch_pins.get(key), pcb_pins.get(key)
    if p is None:
        if s:
            errs.append("%s.%s [%s] has no pad on the PCB footprint" % (key + (s,)))
    elif len(p) != 1:
        errs.append("%s.%s: pads with the same number are on different nets %s" % (key + (sorted(p),)))
    elif s is None:
        if list(p)[0]:
            errs.append("%s.%s [%s] is a PCB pad with no schematic pin" % (key + (list(p)[0],)))
    elif s != list(p)[0]:
        errs.append("%s.%s: schematic net '%s', PCB net '%s'" % (key + (s, list(p)[0])))
nets = len({v for v in sch_pins.values() if v})
print("netlist check: %d parts, %d pins, %d nets: %s" % (len(sch_parts), len(sch_pins), nets,
                                                        "schematic and PCB MATCH" if not errs else "%d MISMATCHES" % len(errs)))
for e in errs[:25]:
    print("   ", e)
sys.exit(1 if errs else 0)
