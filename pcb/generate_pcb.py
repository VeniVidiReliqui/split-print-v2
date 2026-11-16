#!/usr/bin/env python3
"""
split-print-v2 PCB generator.  Run with KiCad's bundled Python (pcbnew API):

  KPY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
  $KPY generate_pcb.py build  60 left     # place everything, pre-route keys, export .dsn
  (autoroute the .dsn with Freerouting -> .ses;  see build.sh)
  $KPY generate_pcb.py finish 60 left     # import .ses, pour ground, save

Output: pcb/out/<variant>_<hand>/split_print_v2_<variant>_<hand>.kicad_pcb
"""
import json
import math
import os
import sys

import wx
wx.Log.EnableLogging(False)      # silence wxWidgets debug chatter from the KiCad Python module
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "layout"))
import circuit as C  # noqa: E402
import layout as L   # noqa: E402

KICAD_FP = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"
if not os.path.isdir(KICAD_FP):
    KICAD_FP = os.environ.get("KICAD10_FOOTPRINT_DIR", "/usr/share/kicad/footprints")
OWN_FP = os.path.join(HERE, "split_print_v2.pretty")

mm = pcbnew.FromMM
KEY_TRACK_W = 0.3
DIODE_LOCAL = (8.1, 3.6)        # diode centre in key-local coordinates
COL_X, COL_VIA_Y = -7.6, 0.6    # column trunk (F.Cu) / via position, key-local
ROW_Y = 9.2                     # row trunk (B.Cu), key-local
ROW_JOG_X = 9.05                # where a row trunk steps to the next column's stagger


def P(x, y):
    return pcbnew.VECTOR2I(mm(x), mm(y))


class Builder:
    def __init__(self, variant, hand):
        self.variant, self.hand = variant, hand
        self.lay = json.load(open(os.path.join(HERE, "..", "layout", "generated", "%s_%s.json" % (variant, hand))))
        bb = self.lay["bbox"]
        self.ox, self.oy = 30.0 - bb[0], 30.0 - bb[1]       # layout -> sheet offset
        self.name = "split_print_v2_%s_%s" % (variant, hand)
        self.outdir = os.path.join(HERE, "out", "%s_%s" % (variant, hand))
        os.makedirs(self.outdir, exist_ok=True)
        self.path = os.path.join(self.outdir, self.name + ".kicad_pcb")
        self.stage = os.path.join(self.outdir, "stage_unrouted.kicad_pcb")
        self.board = None
        self.nets = {}

    # -- helpers -----------------------------------------------------------
    def S(self, x, y):
        """layout coords -> sheet VECTOR2I"""
        return P(x + self.ox, y + self.oy)

    def net(self, name):
        if name not in self.nets:
            ni = pcbnew.NETINFO_ITEM(self.board, name)
            self.board.Add(ni)
            self.nets[name] = ni
        return self.nets[name]

    def load_fp(self, lib, name):
        path = OWN_FP if lib == "split_print_v2" else os.path.join(KICAD_FP, lib + ".pretty")
        fp = pcbnew.FootprintLoad(path, name)
        if fp is None:
            raise RuntimeError("footprint not found: %s:%s" % (lib, name))
        fp.SetFPID(pcbnew.LIB_ID(lib, name))
        return fp

    def place(self, lib, name, ref, value, x, y, side="F", angle=0.0, face=None, nets=None):
        """Place a footprint at layout coords.  angle = degrees clockwise (top view)."""
        fp = self.load_fp(lib, name)
        fp.SetReference(ref)
        fp.SetValue(value)
        self.board.Add(fp)
        fp.SetPosition(self.S(x, y))
        if side == "B":
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        if face is None:
            fp.SetOrientationDegrees(-angle)
        else:
            pad, (tx, ty) = face
            best = None
            for a in (0, 90, 180, 270):
                fp.SetOrientationDegrees(a)
                d = min(math.hypot(pcbnew.ToMM(p.GetPosition().x) - tx - self.ox,
                                   pcbnew.ToMM(p.GetPosition().y) - ty - self.oy)
                        for p in fp.Pads() if p.GetNumber() == pad)
                if best is None or d < best[0] - 1e-6:
                    best = (d, a)
            fp.SetOrientationDegrees(best[1])
        if nets:
            for p in fp.Pads():
                n = nets.get(p.GetNumber())
                if n:
                    p.SetNet(self.net(n))
        return fp

    def pad_xy(self, fp, num):
        """layout coords of the (first) pad with this number"""
        for p in fp.Pads():
            if p.GetNumber() == num:
                return (pcbnew.ToMM(p.GetPosition().x) - self.ox, pcbnew.ToMM(p.GetPosition().y) - self.oy)
        raise KeyError(num)

    def track(self, pts, net, layer=pcbnew.B_Cu, width=KEY_TRACK_W):
        for a, b in zip(pts, pts[1:]):
            if math.hypot(a[0] - b[0], a[1] - b[1]) < 1e-4:
                continue
            t = pcbnew.PCB_TRACK(self.board)
            t.SetStart(self.S(*a))
            t.SetEnd(self.S(*b))
            t.SetWidth(mm(width))
            t.SetLayer(layer)
            t.SetNet(self.net(net))
            t.SetLocked(True)           # scripted copper: exported to the autorouter as "protect"
            self.board.Add(t)

    def via(self, x, y, net, dia=0.6, drill=0.3):
        v = pcbnew.PCB_VIA(self.board)
        v.SetPosition(self.S(x, y))
        v.SetDrill(mm(drill))
        try:
            v.SetWidth(pcbnew.F_Cu, mm(dia))
        except TypeError:
            v.SetWidth(mm(dia))
        v.SetNet(self.net(net))
        v.SetLocked(True)
        self.board.Add(v)

    def text(self, s, x, y, layer, size=1.0, angle=0.0):
        t = pcbnew.PCB_TEXT(self.board)
        t.SetText(s)
        t.SetLayer(layer)
        t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
        t.SetTextThickness(mm(size * 0.15))
        t.SetPosition(self.S(x, y))
        if layer in (pcbnew.B_SilkS, pcbnew.B_Fab):
            t.SetMirrored(True)
        if angle:
            t.SetTextAngleDegrees(angle)
        self.board.Add(t)

    # -- matrix trunks -------------------------------------------------------
    def route_matrix(self):
        """Deterministic row / column trunks for all un-rotated keys.

        Columns: a via beside every switch (on its column stub) and one straight
        F.Cu track down the column at key-local x = COL_X, which is clear of every
        switch hole.  Rows: a B.Cu track in the free strip just below each row
        (key-local y = ROW_Y), stepping between columns to follow the stagger.
        The two fanned thumb keys and the runs to the MCU are left to the autorouter.
        """
        straight = [k for k in self.lay["keys"] if k["rot"] == 0]
        cols, rows = {}, {}
        for k in straight:
            cols.setdefault(round(k["x"], 3), []).append(k)
            rows.setdefault(k["row"], []).append(k)
        for x, ks in cols.items():
            ks.sort(key=lambda k: k["y"])
            net = "COL%d" % ks[0]["col"]
            assert all(k["col"] == ks[0]["col"] for k in ks)
            for k in ks:
                self.via(k["x"] + COL_X, k["y"] + COL_VIA_Y, net)
            self.track([(x + COL_X, ks[0]["y"] + COL_VIA_Y), (x + COL_X, ks[-1]["y"] + COL_VIA_Y)], net,
                       layer=pcbnew.F_Cu)
        cath_x, cath_y = DIODE_LOCAL[0], DIODE_LOCAL[1] + 1.65
        for r, ks in rows.items():
            ks.sort(key=lambda k: k["x"])
            net = "ROW%d" % r
            pts = [(ks[0]["x"] + cath_x, ks[0]["y"] + ROW_Y)]
            for k in ks:
                self.track([(k["x"] + cath_x, k["y"] + cath_y), (k["x"] + cath_x, k["y"] + ROW_Y)], net)
            for a, b in zip(ks, ks[1:]):
                xj = a["x"] + ROW_JOG_X
                pts += [(xj, a["y"] + ROW_Y), (xj, b["y"] + ROW_Y)]
            pts.append((ks[-1]["x"] + cath_x, ks[-1]["y"] + ROW_Y))
            self.track(pts, net)

    # -- build -------------------------------------------------------------
    def build(self):
        self.write_project()
        self.board = pcbnew.BOARD()
        lay = self.lay
        self.net("GND")

        # outline
        pts = lay["outline"]
        for a, b in zip(pts, pts[1:] + pts[:1]):
            s = pcbnew.PCB_SHAPE(self.board)
            s.SetShape(pcbnew.SHAPE_T_SEGMENT)
            s.SetStart(self.S(*a))
            s.SetEnd(self.S(*b))
            s.SetLayer(pcbnew.Edge_Cuts)
            s.SetWidth(mm(0.1))
            self.board.Add(s)

        # keys: switch footprint (MX + Choc hot-swap), diode, three short tracks
        for k in lay["keys"]:
            r, c, a = k["row"], k["col"], k["rot"]
            col, row, mid = "COL%d" % c, "ROW%d" % r, "Net-(DK%d%d-A)" % (r, c)

            def G(lx, ly, k=k, a=a):
                dx, dy = L.rot(lx, ly, a)
                return (k["x"] + dx, k["y"] + dy)

            self.place("split_print_v2", "SW_MX_Choc_Hotswap", "K%d%d" % (r, c), "MX/Choc",
                       k["x"], k["y"], angle=a, nets={"1": col, "2": mid})
            dx, dy = DIODE_LOCAL
            d = self.place("Diode_SMD", "D_SOD-123", "DK%d%d" % (r, c), "1N4148W", *G(dx, dy), side="B",
                           nets={"1": row, "2": mid})
            # cathode (pad 1) towards the bottom of the key, where the row trunk runs
            best = None
            for ang in (0, 90, 180, 270):
                d.SetOrientationDegrees(ang - a)
                px, py = self.pad_xy(d, "1")
                tx, ty = G(dx, dy + 1.65)
                dist = math.hypot(px - tx, py - ty)
                if best is None or dist < best[0]:
                    best = (dist, ang)
            d.SetOrientationDegrees(best[1] - a)
            assert best[0] < 0.01, best
            # column side: MX left pad <-> Choc left pad
            self.track([G(-7.6, -2.54), G(-7.6, 3.75)], col)
            # diode side: MX right pad -> Choc right pad, and -> diode anode
            self.track([G(7.0, -5.08), G(7.0, 6.2), G(4.0, 6.2)], mid)
            self.track([G(7.0, dy - 1.65), G(dx, dy - 1.65)], mid)

        self.route_matrix()

        # mounting holes
        for h in lay["holes"]:
            self.place("split_print_v2", "MountingHole_M2_2.4mm", h["name"], "M2", h["x"], h["y"])

        # controller block
        b = lay["block"]
        placed = {}
        for prt in C.parts(lay["rows"], self.hand):
            lib, name = C.LIB[prt["fp"]]
            face = prt["face"]
            if face:
                face = (face[0], (b["x"] + face[1][0], b["y"] + face[1][1]))
            fp = self.place(lib, name, prt["ref"], prt["value"], b["x"] + prt["x"], b["y"] + prt["y"],
                            side=prt["side"], face=face, nets=prt["nets"])
            info = C.PARTS.get(prt["value"])
            if info:
                self.set_field(fp, "LCSC", info[2])
                self.set_field(fp, "MPN", info[1])
            if prt.get("no_bom"):
                fp.SetExcludedFromBOM(True)
                fp.SetExcludedFromPosFiles(True)
            placed[prt["ref"]] = fp
            if prt.get("label"):
                self.text(prt["label"], b["x"] + prt["x"], b["y"] + prt["y"] + (9.5 if prt["fp"] == "USBC" else 4.2),
                          pcbnew.B_SilkS, 1.0)
                if prt["fp"] == "USBC":
                    self.text(prt["label"], b["x"] + prt["x"], b["y"] + 9.5, pcbnew.F_SilkS, 1.2)

        # each crystal load cap must sit beside the crystal terminal it is wired to
        y1 = placed["Y1"]
        for ref in ("C4", "C5"):
            cx, cy = self.pad_xy(placed[ref], "1")
            near = min(("1", "3"), key=lambda n: math.hypot(self.pad_xy(y1, n)[0] - cx, self.pad_xy(y1, n)[1] - cy))
            want = [p.GetNetname() for p in placed[ref].Pads() if p.GetNumber() == "1"][0]
            assert want == ("XIN" if near == "1" else "XOUT_R"), (ref, want, near)

        # sanity: MCU orientation as assumed by circuit.py (top view: pin 46 north-west, pin 1 north-east)
        u1 = placed["U1"]
        mx, my = b["x"] + C.MCU_X, b["y"] + C.MCU_Y
        for pin, (ex, ey) in {"46": (-2.8, -3.45), "60": (2.8, -3.45), "1": (3.45, -2.8), "30": (-2.8, 3.45)}.items():
            px, py = self.pad_xy(u1, pin)
            assert abs(px - mx - ex) < 0.01 and abs(py - my - ey) < 0.01, (pin, px - mx, py - my)

        # ground vias under the MCU's exposed pad (0.3 mm drill; the library's
        # "ThermalVias" variant uses 0.2 mm drills, below the cheap-fab minimum)
        for dx, dy in ((0, 0), (-1.1, -1.1), (1.1, -1.1), (-1.1, 1.1), (1.1, 1.1)):
            self.via(mx + dx, my + dy, "GND")

        # Core-regulator escape, scripted (see docs/DESIGN.md).  C6 straddles pin 48:
        # PGND (47) and VREG_VIN (49) run straight into its pads, which keeps the
        # switching loop as small as it can be.  VREG_LX (48) and VREG_FB (50) cannot
        # get out past C6 on the bottom layer, so they drop through vias in the ring
        # between the pin row and the exposed pad and leave on the top layer.
        self.track([(mx - 2.4, my - 3.45), (mx - 2.4, my - 5.3)], "GND", width=0.2)
        self.track([(mx - 1.6, my - 3.45), (mx - 1.6, my - 5.3)], "+3V3", width=0.2)
        self.track([(mx - 2.0, my - 3.45), (mx - 2.0, my - 2.4)], "VREG_LX", width=0.2)
        self.via(mx - 2.0, my - 2.4, "VREG_LX")
        self.track([(mx - 2.0, my - 2.4), (mx - 2.0, my - 5.2), (mx - 4.55, my - 7.75)], "VREG_LX",
                   layer=pcbnew.F_Cu, width=0.3)
        self.via(mx - 4.55, my - 7.75, "VREG_LX")
        self.track([(mx - 4.55, my - 7.75), (mx - 4.55, my - 6.3)], "VREG_LX", width=0.3)
        self.track([(mx - 1.2, my - 3.45), (mx - 1.2, my - 2.4)], "+1V1", width=0.2)
        self.via(mx - 1.2, my - 2.4, "+1V1")

        # silkscreen
        tx, ty = b["x"] + 20, b["y"] + 44.5
        title = "split-print v2  %s-key  %s" % (self.variant, self.hand.upper())
        self.text(title, tx, ty, pcbnew.B_SilkS, 1.2)
        self.text(title, tx, ty, pcbnew.F_SilkS, 1.2)
        self.text("LINK port is NOT USB - connect only to the other half", b["x"] + 20, b["y"] + 46.4,
                  pcbnew.F_SilkS, 0.8)

        pcbnew.SaveBoard(self.stage, self.board)
        self.write_project("stage_unrouted")
        ok = self.export_dsn(pcbnew.LoadBoard(self.stage))
        print("built %s  footprints=%d  nets=%d  dsn=%s" % (
            self.name, len(self.board.GetFootprints()), self.board.GetNetCount(), ok))

    def export_dsn(self, board):
        board.SynchronizeNetsAndNetClasses(True)     # so the DSN carries the net classes
        dsn = os.path.join(self.outdir, self.name + ".dsn")
        ok = pcbnew.ExportSpecctraDSN(board, dsn)
        self.patch_dsn(dsn)
        return ok

    def redsn(self):
        """Re-export the DSN including the current autorouter result, for another routing attempt."""
        board = pcbnew.LoadBoard(self.stage)
        if not pcbnew.ImportSpecctraSES(board, os.path.join(self.outdir, self.name + ".ses")):
            raise RuntimeError("SES import failed")
        print("re-exported dsn with routes: %s" % self.export_dsn(board))

    def patch_dsn(self, dsn):
        """KiCad writes 0.2 mm as the global / default-class clearance whatever the
        Default net class says; that makes the 0.4 mm-pitch MCU pins unroutable.
        Put the real Default clearance back."""
        import re
        cl = "(clearance %d)" % round(C.NETCLASSES["Default"][0] * 1000)
        txt = open(dsn).read()
        # board boundary -> 0.5 mm inset, so routed copper keeps clear of the edge
        a = txt.index("(boundary")
        b = txt.index("(via ", a)
        pts = " ".join("%d %d" % (round((x + self.ox) * 1000), -round((y + self.oy) * 1000))
                       for x, y in self.lay["route_boundary"] + self.lay["route_boundary"][:1])
        txt = txt[:a] + "(boundary\n      (path pcb 0  %s)\n    )\n    " % pts + txt[b:]
        txt = txt.replace("(clearance 200)", cl, 1)                     # (structure (rule ...))
        txt = re.sub(r"(\(class kicad_default .*?\(rule\s+\(width \d+\)\s+)\(clearance \d+\)",
                     lambda m: m.group(1) + cl, txt, flags=re.S)
        open(dsn, "w").write(txt)

    def set_field(self, fp, name, value):
        try:
            f = pcbnew.PCB_FIELD(fp, pcbnew.FIELD_T_USER, name)
            f.SetText(value)
            f.SetVisible(False)
            f.SetLayer(pcbnew.F_Fab if fp.GetLayer() == pcbnew.F_Cu else pcbnew.B_Fab)
            fp.Add(f)
        except Exception as e:  # field API differs between KiCad versions; not essential
            if not getattr(self, "_warned", False):
                print("note: could not set footprint fields (%s)" % e)
                self._warned = True

    # -- finish --------------------------------------------------------------
    def finish(self):
        self.board = pcbnew.LoadBoard(self.stage)
        for n in ("GND",):
            self.nets[n] = self.board.FindNet(n)
        ses = os.path.join(self.outdir, self.name + ".ses")
        if not pcbnew.ImportSpecctraSES(self.board, ses):
            raise RuntimeError("SES import failed")
        # The router leaves ~0.05 mm slivers where it meets the scripted tracks; drop them,
        # then reload so the SWIG wrappers are fresh before zones are created.
        short = [t for t in self.board.GetTracks()
                 if t.Type() != pcbnew.PCB_VIA_T and t.GetLength() < mm(0.1)]
        for t in short:
            self.board.RemoveNative(t)
        tmp = os.path.join(self.outdir, "stage_routed.kicad_pcb")
        pcbnew.SaveBoard(tmp, self.board)
        self.board = pcbnew.LoadBoard(tmp)
        self.nets["GND"] = self.board.FindNet("GND")
        os.remove(tmp)
        for ext in (".kicad_prl", ".kicad_pro"):
            if os.path.exists(tmp[:-10] + ext):
                os.remove(tmp[:-10] + ext)
        pts = self.lay["outline"]
        for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
            z = pcbnew.ZONE(self.board)
            z.SetLayer(layer)
            z.SetNet(self.nets["GND"])
            z.SetZoneName("GND_%s" % ("F" if layer == pcbnew.F_Cu else "B"))
            o = z.Outline()
            o.NewOutline()
            for x, y in pts:
                o.Append(mm(x + self.ox), mm(y + self.oy))
            z.SetLocalClearance(mm(0.25))
            z.SetMinThickness(mm(0.2))
            z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
            z.SetThermalReliefGap(mm(0.25))
            z.SetThermalReliefSpokeWidth(mm(0.3))
            z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
            self.board.Add(z)
        for t in self.board.GetTracks():
            t.SetLocked(False)
        pcbnew.ZONE_FILLER(self.board).Fill(self.board.Zones())
        pcbnew.SaveBoard(self.path, self.board)
        self.write_project()
        tracks = [t for t in self.board.GetTracks()]
        vias = sum(1 for t in tracks if t.Type() == pcbnew.PCB_VIA_T)
        print("finished %s  track segments=%d  vias=%d" % (self.name, len(tracks) - vias, vias))

    def tidy(self):
        """Delete tracks that DRC reports as dangling (router leftovers lying on scripted copper)."""
        import re
        self.board = pcbnew.LoadBoard(self.path)
        drc = json.load(open(os.path.join(self.outdir, "drc.json")))
        want = []
        for v in drc["violations"]:
            if v["type"] == "track_dangling":
                it = v["items"][0]
                m = re.search(r"length ([0-9.]+) mm", it["description"])
                want.append((it["pos"]["x"], it["pos"]["y"], float(m.group(1)) if m else None))
        doomed = []
        for t in self.board.GetTracks():
            if t.Type() == pcbnew.PCB_VIA_T:
                continue
            ends = [(pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)) for p in (t.GetStart(), t.GetEnd())]
            ln = pcbnew.ToMM(t.GetLength())
            for x, y, wl in want:
                if (wl is None or abs(wl - ln) < 0.002) and any(abs(ex - x) < 0.02 and abs(ey - y) < 0.02 for ex, ey in ends):
                    doomed.append(t)
                    break
        for t in doomed:
            self.board.RemoveNative(t)
        pcbnew.ZONE_FILLER(self.board).Fill(self.board.Zones())
        pcbnew.SaveBoard(self.path, self.board)
        self.write_project()
        print("  tidy: removed %d dangling track(s)" % len(doomed))

    def rename_keys(self):
        """One-off migration: SWrc/Drc -> Krc/DKrc on an already-routed board (KiCad reads
        'D01' and 'D1' as the same reference, which collided with the controller parts)."""
        import re
        self.board = pcbnew.LoadBoard(self.path)
        n = 0
        for fp in self.board.GetFootprints():
            m = re.fullmatch(r"(SW|D)(\d\d)", fp.GetReference())
            if m:
                fp.SetReference(("K" if m.group(1) == "SW" else "DK") + m.group(2))
                n += 1
        for net in self.board.GetNetInfo().NetsByNetcode().values():
            m = re.fullmatch(r"Net-\(D(\d\d)-A\)", net.GetNetname())
            if m:
                net.SetNetname("Net-(DK%s-A)" % m.group(1))
        pcbnew.SaveBoard(self.path, self.board)
        self.write_project()
        print("  renamed %d matrix footprints" % n)

    def link(self):
        """Tie the board to its generated schematic so KiCad's schematic-parity check and
        'Update PCB from Schematic' see them as one design:  footprint -> symbol links,
        the symbol fields (MPN, LCSC) on every footprint, and the 'unconnected-(...)' nets
        that KiCad gives to deliberately unused pins.  argv[4] = schematic netlist."""
        import uuid
        sys.path.insert(0, os.path.join(HERE, "..", "tools"))
        from gen_schematic import parse, find
        self.board = pcbnew.LoadBoard(self.path)
        net = parse(open(sys.argv[4]).read())
        one = lambda e, k: str(find(e, k)[0][1])
        fields = {}
        for c in find(find(net, "components")[0], "comp"):
            fl = find(c, "fields")
            fields[one(c, "ref")] = {str(f[1][1]): str(f[2]) for f in (find(fl[0], "field") if fl else [])
                                     if len(f) > 2 and str(f[1][1]) in ("MPN", "LCSC")}
        nc = {}
        for n in find(find(net, "nets")[0], "net"):
            if one(n, "name").startswith("unconnected-"):
                for node in find(n, "node"):
                    nc[(one(node, "ref"), one(node, "pin"))] = one(n, "name")
        for fp in self.board.GetFootprints():
            ref = fp.GetReference()
            sym = uuid.uuid5(uuid.NAMESPACE_URL, "split-print-v2/%s/sym/%s" % (self.name, ref))
            fp.SetPath(pcbnew.KIID_PATH("/%s" % sym))
            have = {f.GetName() for f in fp.GetFields()}
            for k, v in fields.get(ref, {}).items():
                if k not in have:
                    self.set_field(fp, k, v)
            for p in fp.Pads():
                name = nc.get((ref, p.GetNumber()))
                if name and not p.GetNetname():
                    ni = self.board.FindNet(name)
                    if ni is None:
                        ni = pcbnew.NETINFO_ITEM(self.board, name)
                        self.board.Add(ni)
                    p.SetNet(ni)
        pcbnew.ZONE_FILLER(self.board).Fill(self.board.Zones())
        pcbnew.SaveBoard(self.path, self.board)
        self.write_project()

    def patch(self):
        """Add the tracks/vias computed by tools/patch_route.py, then re-pour the zones."""
        self.board = pcbnew.LoadBoard(self.path)
        data = json.load(open(os.path.join(self.outdir, "patch.json")))
        for x0, y0, x1, y1, w, front, net in data["tracks"]:
            t = pcbnew.PCB_TRACK(self.board)
            t.SetStart(P(x0, y0))
            t.SetEnd(P(x1, y1))
            t.SetWidth(mm(w))
            t.SetLayer(pcbnew.F_Cu if front else pcbnew.B_Cu)
            t.SetNet(self.board.FindNet(net))
            self.board.Add(t)
        for x, y, dia, drill, net in data["vias"]:
            v = pcbnew.PCB_VIA(self.board)
            v.SetPosition(P(x, y))
            v.SetDrill(mm(drill))
            v.SetWidth(pcbnew.F_Cu, mm(dia))
            v.SetNet(self.board.FindNet(net))
            self.board.Add(v)
        pcbnew.ZONE_FILLER(self.board).Fill(self.board.Zones())
        pcbnew.SaveBoard(self.path, self.board)
        self.write_project()

    # -- project file (net classes + design rules) ---------------------------
    def write_project(self, proj=None):
        proj = proj or self.name
        classes = []
        for name, (cl, tw, vd, vh) in C.NETCLASSES.items():
            classes.append({"name": name, "clearance": cl, "track_width": tw, "via_diameter": vd, "via_drill": vh,
                            "microvia_diameter": 0.3, "microvia_drill": 0.1, "diff_pair_width": 0.2,
                            "diff_pair_gap": 0.25, "diff_pair_via_gap": 0.25, "bus_width": 12, "wire_width": 6,
                            "line_style": 0, "pcb_color": "rgba(0, 0, 0, 0.000)",
                            "schematic_color": "rgba(0, 0, 0, 0.000)", "priority": 2147483647 if name == "Default" else 0})
        pro = {
            "board": {"design_settings": {
                "rules": {"min_clearance": 0.127, "min_track_width": 0.127, "min_via_diameter": 0.5,
                          "min_through_hole_diameter": 0.3, "min_via_annular_width": 0.13,
                          "min_hole_clearance": 0.2, "min_hole_to_hole": 0.25,
                          "min_copper_edge_clearance": 0.3, "min_silk_clearance": 0.0,
                          "min_microvia_diameter": 0.2, "min_microvia_drill": 0.1,
                          "solder_mask_to_copper_clearance": 0.0, "min_text_height": 0.6,
                          "min_text_thickness": 0.08, "use_height_for_length_calcs": True},
                "rule_severities": {"lib_footprint_issues": "ignore", "lib_footprint_mismatch": "ignore",
                                    "silk_over_copper": "ignore", "silk_overlap": "ignore",
                                    "silk_edge_clearance": "ignore", "text_height": "ignore",
                                    "text_thickness": "ignore"},
                "defaults": {}, "track_widths": [0.0, 0.2, 0.25, 0.3, 0.4],
                "via_dimensions": [{"diameter": 0.0, "drill": 0.0}, {"diameter": 0.6, "drill": 0.3}],
            }},
            "net_settings": {"classes": classes, "meta": {"version": 4},
                             "netclass_patterns": [{"netclass": c, "pattern": n} for n, c in C.NET_CLASS.items()]},
            "meta": {"filename": proj + ".kicad_pro", "version": 3},
        }
        with open(os.path.join(self.outdir, proj + ".kicad_pro"), "w") as f:
            json.dump(pro, f, indent=2)


if __name__ == "__main__":
    cmd, variant, hand = sys.argv[1:4]
    b = Builder(variant, hand)
    getattr(b, cmd)()
