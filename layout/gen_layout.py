#!/usr/bin/env python3
"""
Compute the board outline for every variant/hand and write
layout/generated/<variant>_<hand>.json (+ a preview PNG).

Needs shapely (+ matplotlib for the preview):  pip install shapely matplotlib
"""
import json
import os
import sys

from shapely.geometry import Polygon, Point, box
from shapely.ops import unary_union

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layout as L  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "generated")


def key_cell(k, grow=0.0):
    h = L.H + grow
    pts = [L.rot(dx, dy, k["rot"]) for dx, dy in ((-h, -h), (h, -h), (h, h), (-h, h))]
    return Polygon([(k["x"] + px, k["y"] + py) for px, py in pts])


def outline_left(variant):
    lay = L.layout(variant, "left")
    shapes = [key_cell(k, L.EDGE_MARGIN) for k in lay["keys"]]
    b = lay["block"]
    b5 = lay["keys"][-1]
    x_right = max(b["x"] + b["w"], max(p[0] for p in key_cell(b5, L.EDGE_MARGIN).exterior.coords))
    # MCU region: from the inner column to the right edge, top edge down to the thumb fan
    shapes.append(box(b["x"] - L.BLOCK_GAP, lay["y_top"], x_right, b5["y"]))
    # straight top edge across the whole board
    shapes.append(box(-L.H - L.EDGE_MARGIN, lay["y_top"], x_right, 0))
    for h in lay["holes"]:
        shapes.append(Point(h["x"], h["y"]).buffer(4.6))
    u = unary_union(shapes)
    u = u.buffer(L.CLOSE_R, join_style=1).buffer(-L.CLOSE_R, join_style=1)      # close notches
    u = u.buffer(-L.ROUND_R, join_style=1).buffer(L.ROUND_R, join_style=1, resolution=8)  # round corners
    u = u.simplify(0.01)
    assert u.geom_type == "Polygon" and not u.interiors
    pts = lambda g: [(round(x, 3), round(y, 3)) for x, y in list(g.exterior.coords)[:-1]]
    # inset copy: handed to the autorouter as the board boundary so tracks keep off the edge
    return pts(u), pts(u.buffer(-0.5, join_style=1).simplify(0.01))


def main():
    os.makedirs(OUT, exist_ok=True)
    for variant in L.VARIANTS:
        left, inset = outline_left(variant)
        for hand in L.HANDS:
            lay = L.layout(variant, hand)
            lay["outline"] = left if hand == "left" else [(-x, y) for x, y in reversed(left)]
            lay["route_boundary"] = inset if hand == "left" else [(-x, y) for x, y in reversed(inset)]
            xs = [p[0] for p in lay["outline"]]
            ys = [p[1] for p in lay["outline"]]
            lay["bbox"] = [min(xs), min(ys), max(xs), max(ys)]
            path = os.path.join(OUT, "%s_%s.json" % (variant, hand))
            with open(path, "w") as f:
                json.dump(lay, f, indent=1)
            print("wrote %s  %d keys  board %.1f x %.1f mm" % (
                path, len(lay["keys"]), max(xs) - min(xs), max(ys) - min(ys)))
    try:
        preview()
    except ImportError:
        print("matplotlib not installed; skipping preview")


def preview():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(2, 2, figsize=(18, 13))
    for i, variant in enumerate(L.VARIANTS):
        for j, hand in enumerate(L.HANDS):
            ax = axes[i][j]
            lay = json.load(open(os.path.join(OUT, "%s_%s.json" % (variant, hand))))
            o = lay["outline"] + [lay["outline"][0]]
            ax.plot([p[0] for p in o], [p[1] for p in o], "k-", lw=1.5)
            for k in lay["keys"]:
                c = list(key_cell(k, -0.5).exterior.coords)
                ax.plot([p[0] for p in c], [p[1] for p in c], "b-", lw=0.8)
                ax.text(k["x"], k["y"], "r%d c%d" % (k["row"], k["col"]), ha="center", va="center", fontsize=7)
            for h in lay["holes"]:
                ax.add_patch(plt.Circle((h["x"], h["y"]), 1.2, color="r"))
                ax.add_patch(plt.Circle((h["x"], h["y"]), 3.0, fill=False, color="r", lw=0.5))
            b = lay["block"]
            ax.add_patch(plt.Rectangle((b["x"], b["y"]), b["w"], b["h"], fill=False, color="g", ls="--"))
            for x, lab in ((b["usb_host_x"], "USB"), (b["usb_link_x"], "LINK")):
                ax.add_patch(plt.Rectangle((x - 4.5, b["y"] - 1), 9, 7.5, color="orange", alpha=0.6))
                ax.text(x, b["y"] + 9, lab, ha="center", fontsize=7)
            ax.add_patch(plt.Rectangle((b["mcu"][0] - 3.5, b["mcu"][1] - 3.5), 7, 7, color="gray"))
            ax.set_aspect("equal")
            ax.invert_yaxis()
            ax.set_title("%s-key, %s half (top view)" % (variant, hand))
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "layout_preview.png"), dpi=70)


if __name__ == "__main__":
    main()
