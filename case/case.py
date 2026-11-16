#!/usr/bin/env python3
"""
split-print-v2 case generator (build123d).

For every variant (60 / 48) and hand (left / right) this writes, to case/out/:
    tray_<variant>_<hand>         bottom tray (same for MX and Choc)
    plate_mx_<variant>_<hand>     top plate for Cherry-MX-style switches
    plate_choc_<variant>_<hand>   top plate for Kailh Choc v1 low-profile switches
as both .step (editable CAD) and .stl (print).

  pip install build123d shapely
  python case.py            # everything
  python case.py 60 left    # one board

Geometry comes from layout/generated/*.json (run layout/gen_layout.py first),
so the case always matches the PCB.

CAD coordinates: x right, y away from the user, z up, z = 0 at the PCB top
surface.  (Layout files use y-down; we flip y here.)
"""
import json
import os
import sys

from shapely import affinity
from shapely.geometry import Point, Polygon as SPoly, box
from shapely.ops import unary_union
from build123d import Cone, Cylinder, Polygon, Pos, export_step, export_stl, extrude

HERE = os.path.dirname(os.path.abspath(__file__))
GEN = os.path.join(HERE, "..", "layout", "generated")
OUT = os.path.join(HERE, "out")

# ---- tunables not shared with the PCB ---------------------------------------
PRINT_TOL = 0.0          # added to every switch cutout side (raise to ~0.1 if switches are tight)
USB_CUT_W = 13.0         # opening for the USB-C plug overmold
USB_CUT_BELOW = 5.2      # opening extends this far below the PCB underside
BTN_HOLE_D = 3.5         # RESET / BOOT access holes in the floor
POST_D = 3.0             # PCB support posts
CSK_D = 4.4              # countersink for M2 flat-head screws
CSK_DEPTH = 1.0
USB_RELIEF = 0.8         # pocket in plate underside over the USB shell legs / plug overmold


def rot_pt(x, y, deg):
    import math
    a = math.radians(deg)
    return (x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a))


def square(k, side):
    h = side / 2.0
    return SPoly([(k["x"] + dx, k["y"] + dy) for dx, dy in
                  (rot_pt(sx * h, sy * h, k["rot"]) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)))])


def circle(x, y, d):
    return Point(x, y).buffer(d / 2.0, resolution=24)


def flip(g):
    """layout (y down) -> CAD (y up)"""
    return affinity.scale(g, xfact=1, yfact=-1, origin=(0, 0))


def cyl(x, y, d, z0, z1):
    """True cylinder at LAYOUT (x, y) between z0 and z1."""
    return Pos(x, -y, (z0 + z1) / 2.0) * Cylinder(d / 2.0, z1 - z0)


def face(poly):
    f = Polygon(*[(x, y) for x, y in list(poly.exterior.coords)[:-1]], align=None)
    for ring in poly.interiors:
        f -= Polygon(*[(x, y) for x, y in list(ring.coords)[:-1]], align=None)
    return f


def prism(geom, z0, z1):
    """Extrude a shapely (Multi)Polygon given in LAYOUT coords between z0 and z1."""
    geom = flip(geom)
    polys = [geom] if geom.geom_type == "Polygon" else list(geom.geoms)
    out = None
    for p in polys:
        if p.area < 1e-6:
            continue
        s = Pos(0, 0, z0) * extrude(face(p), z1 - z0)
        out = s if out is None else out + s
    return out


class Case:
    def __init__(self, variant, hand):
        self.lay = json.load(open(os.path.join(GEN, "%s_%s.json" % (variant, hand))))
        self.tag = "%s_%s" % (variant, hand)
        st = self.st = self.lay["stack"]
        self.outline = SPoly(self.lay["outline"])
        self.outer = self.outline.buffer(st["pcb_gap"] + st["wall_t"], join_style=1, resolution=6).simplify(0.02)
        self.z_pcb_bot = -st["pcb_t"]
        self.z_floor = self.z_pcb_bot - st["under_pcb_clear"]
        self.z_bot = self.z_floor - st["floor_t"]

    # ---- bottom tray ----------------------------------------------------------
    def tray(self):
        lay, st = self.lay, self.st
        b = lay["block"]
        ytop = lay["y_top"]
        body = prism(self.outer, self.z_bot, 0)
        # PCB pocket
        body -= prism(self.outline.buffer(st["pcb_gap"], join_style=1), self.z_pcb_bot, 0)
        # component cavity under the PCB, leaving the perimeter ledge the PCB rests on
        cavity = self.outline.buffer(-st["ledge_w"], join_style=1)
        usb_x = (b["usb_host_x"], b["usb_link_x"])
        # no ledge behind the USB-C receptacles
        cavity = unary_union([cavity] + [box(x - USB_CUT_W / 2, ytop - st["pcb_gap"], x + USB_CUT_W / 2, ytop + 2.0)
                                         for x in usb_x])
        body -= prism(cavity, self.z_floor, self.z_pcb_bot)
        # screw bosses and PCB support posts stand on the floor, up to the PCB underside
        for h in lay["holes"]:
            body += cyl(h["x"], h["y"], st["boss_d"], self.z_floor - 0.1, self.z_pcb_bot)
        for x, y in self.posts():
            body += cyl(x, y, POST_D, self.z_floor - 0.1, self.z_pcb_bot)
        # USB-C plug openings through the back wall
        for x in usb_x:
            slot = box(x - USB_CUT_W / 2, ytop - st["pcb_gap"] - st["wall_t"] - 1.0, x + USB_CUT_W / 2, ytop + 0.01)
            body -= prism(slot, self.z_pcb_bot - USB_CUT_BELOW, 0)
        # heat-set insert pockets + screw run-out
        for h in lay["holes"]:
            body -= cyl(h["x"], h["y"], st["insert_hole_d"], self.z_pcb_bot - st["insert_depth"], self.z_pcb_bot + 0.01)
            body -= cyl(h["x"], h["y"], st["screw_clear_d"], self.z_bot + 0.8, self.z_pcb_bot)
        # RESET / BOOT access holes
        for x, y in (b["btn_reset"], b["btn_boot"]):
            body -= cyl(x, y, BTN_HOLE_D, self.z_bot - 0.01, self.z_floor + 0.01)
        return body

    def posts(self):
        """PCB support posts: in the free strip between two rows of the same column."""
        U, m = self.lay["U"], self.lay["main_rows"]
        pts = []
        for k in self.lay["keys"]:
            if k.get("thumb") is None and k["col"] in (1, 4) and k["row"] % 2 == 0 and k["row"] < m - 1:
                pts.append((k["x"], k["y"] + 0.535 * U))
        return pts

    # ---- top plates -----------------------------------------------------------
    def plate(self, kind):
        lay, st = self.lay, self.st
        t, lip = st[kind + "_plate_t"], st[kind + "_lip_t"]
        cut, relief = st[kind + "_cutout"] + 2 * PRINT_TOL, st[kind + "_relief"]
        b = lay["block"]
        ytop = lay["y_top"]
        body = prism(self.outer.difference(unary_union([square(k, cut) for k in lay["keys"]])), 0, t)
        for h in lay["holes"]:
            body -= cyl(h["x"], h["y"], st["screw_clear_d"], -0.01, t + 0.01)
        # clip relief under every switch: leaves a `lip`-thick rim for the switch to latch on
        body -= prism(unary_union([square(k, relief) for k in lay["keys"]]), 0, t - lip)
        # pocket over the USB-C shell legs and the plug overmold
        for x in (b["usb_host_x"], b["usb_link_x"]):
            pocket = box(x - USB_CUT_W / 2, ytop - st["pcb_gap"] - st["wall_t"] - 1.0, x + USB_CUT_W / 2, ytop + 6.0)
            body -= prism(pocket, 0, USB_RELIEF)
        # countersinks
        for h in lay["holes"]:
            body -= Pos(h["x"], -h["y"], t - CSK_DEPTH / 2) * Cone(st["screw_clear_d"] / 2, CSK_D / 2, CSK_DEPTH)
        return body

    def export(self):
        os.makedirs(OUT, exist_ok=True)
        parts = {"tray": self.tray(), "plate_mx": self.plate("mx"), "plate_choc": self.plate("choc")}
        for name, solid in parts.items():
            base = os.path.join(OUT, "%s_%s" % (name, self.tag))
            export_step(solid, base + ".step")
            export_stl(solid, base + ".stl", tolerance=0.02, angular_tolerance=0.2)
            bb = solid.bounding_box()
            print("%-22s %6.1f x %6.1f x %4.1f mm   volume %6.1f cm3   valid=%s" % (
                os.path.basename(base), bb.size.X, bb.size.Y, bb.size.Z, solid.volume / 1000.0, solid.is_valid))
        self.preview(parts)
        return parts

    def preview(self, parts):
        """Hidden-line drawing of the three parts -> case/out/preview_<tag>.png (needs matplotlib)."""
        try:
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt
        except ImportError:
            return
        fig, axes = plt.subplots(1, 3, figsize=(24, 8))
        for ax, (name, solid) in zip(axes, parts.items()):
            c = solid.bounding_box().center()
            vis, _hid = solid.project_to_viewport((c.X - 90, c.Y - 220, 260), viewport_up=(0, 0, 1), look_at=(c.X, c.Y, c.Z))
            for e in vis:
                n = 2 if e.geom_type.name == "LINE" else 16
                pts = [e.position_at(i / (n - 1)) for i in range(n)]
                ax.plot([p.X for p in pts], [p.Y for p in pts], "k-", lw=0.5)
            ax.set_aspect("equal")
            ax.axis("off")
            ax.set_title("%s_%s" % (name, self.tag))
        fig.tight_layout()
        fig.savefig(os.path.join(OUT, "preview_%s.png" % self.tag), dpi=60)
        plt.close(fig)


if __name__ == "__main__":
    if len(sys.argv) == 3:
        todo = [(sys.argv[1], sys.argv[2])]
    else:
        todo = [(v, h) for v in ("60", "48") for h in ("left", "right")]
    for v, h in todo:
        Case(v, h).export()
