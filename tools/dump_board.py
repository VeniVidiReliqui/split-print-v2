#!/usr/bin/env python3
"""Dump pads/tracks/vias/outline of a .kicad_pcb to JSON (run with KiCad's python). Used by plot_board.py."""
import json, sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
T = pcbnew.ToMM
out = {"pads": [], "pad_polys": [], "tracks": [], "vias": [], "edge": [], "refs": []}
for fp in b.GetFootprints():
    out["refs"].append([fp.GetReference(), T(fp.GetPosition().x), T(fp.GetPosition().y), fp.GetLayer() == pcbnew.B_Cu])
    for p in fp.Pads():
        bb = p.GetBoundingBox()
        try:    # exact (rotated) pad outline, for tools/check_fit.py
            lyr = pcbnew.B_Cu if p.IsOnLayer(pcbnew.B_Cu) else pcbnew.F_Cu
            ol = p.GetEffectivePolygon(lyr, pcbnew.ERROR_INSIDE).Outline(0)
            out["pad_polys"].append([[T(ol.CPoint(i).x), T(ol.CPoint(i).y)] for i in range(ol.PointCount())])
        except Exception:
            out["pad_polys"].append(None)
        out["pads"].append([T(bb.GetLeft()), T(bb.GetTop()), T(bb.GetWidth()), T(bb.GetHeight()), p.GetNetname(),
                            fp.GetReference() + "." + p.GetNumber(), p.IsOnLayer(pcbnew.F_Cu), p.IsOnLayer(pcbnew.B_Cu),
                            T(p.GetDrillSize().x)])
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T:
        out["vias"].append([T(t.GetPosition().x), T(t.GetPosition().y), T(t.GetWidth(pcbnew.F_Cu)), t.GetNetname()])
    else:
        out["tracks"].append([T(t.GetStart().x), T(t.GetStart().y), T(t.GetEnd().x), T(t.GetEnd().y), T(t.GetWidth()),
                              t.GetLayer() == pcbnew.F_Cu, t.GetNetname()])
for d in b.GetDrawings():
    if d.GetLayer() == pcbnew.Edge_Cuts:
        out["edge"].append([T(d.GetStart().x), T(d.GetStart().y), T(d.GetEnd().x), T(d.GetEnd().y)])
json.dump(out, open(sys.argv[2], "w"))
