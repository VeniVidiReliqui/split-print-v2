#!/usr/bin/env python3
"""
Cross-check the generated PCBs against the case geometry:
  * tray bosses / support posts / perimeter ledge must not sit on bottom-side pads
  * USB-C cut-outs and button access holes must line up with the placed parts
Run with KiCad's python for the dump step, e.g.:
  $KPY tools/dump_board.py pcb/out/60_left/split_print_v2_60_left.kicad_pcb /tmp/d.json
  python3 tools/check_fit.py 60 left /tmp/d.json          (needs shapely)
"""
import json, os, sys
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "case"))
variant, hand, dump = sys.argv[1:4]
lay = json.load(open(os.path.join(ROOT, "layout", "generated", "%s_%s.json" % (variant, hand))))
d = json.load(open(dump))
ox, oy = 30.0 - lay["bbox"][0], 30.0 - lay["bbox"][1]
st = lay["stack"]
def shape(p, poly):
    if poly and len(poly) >= 3:
        return Polygon([(x - ox, y - oy) for x, y in poly])
    return box(p[0] - ox, p[1] - oy, p[0] - ox + p[2], p[1] - oy + p[3])
pads = [(shape(p, q), p[5]) for p, q in zip(d["pads"], d["pad_polys"]) if p[7] and p[4]]
refs = {r[0]: (r[1] - ox, r[2] - oy) for r in d["refs"]}
ok = True
def report(name, shape, min_gap, skip=()):
    global ok
    worst = min(((shape.distance(g), n) for g, n in pads if not n.startswith(skip)), default=(99, "-"))
    flag = "ok " if worst[0] >= min_gap else "BAD"
    ok &= worst[0] >= min_gap
    print("  %s %-28s nearest bottom pad %-9s %.2f mm" % (flag, name, worst[1], worst[0]))
for h in lay["holes"]:
    report("boss %s" % h["name"], Point(h["x"], h["y"]).buffer(st["boss_d"] / 2), 0.3)
U, m = lay["U"], lay["main_rows"]
posts = [(k["x"], k["y"] + 0.535 * U) for k in lay["keys"]
         if k.get("thumb") is None and k["col"] in (1, 4) and k["row"] % 2 == 0 and k["row"] < m - 1]
for i, (x, y) in enumerate(posts):
    report("post %d" % i, Point(x, y).buffer(1.5), 0.3)
outline = Polygon(lay["outline"])
ledge = outline.difference(outline.buffer(-st["ledge_w"], join_style=1))
b = lay["block"]
usb = unary_union([box(x - 6.5, lay["y_top"] - 1, x + 6.5, lay["y_top"] + 2.0) for x in (b["usb_host_x"], b["usb_link_x"])])
report("perimeter ledge", ledge.difference(usb), 0.2, skip=("J1.", "J2."))
for ref, x in (("J1", b["usb_host_x"]), ("J2", b["usb_link_x"])):
    dx = abs(refs[ref][0] - x)
    print("  %s %s vs case opening: offset %.2f mm" % ("ok " if dx < 0.05 else "BAD", ref, dx)); ok &= dx < 0.05
for ref, (x, y) in (("SW1", b["btn_reset"]), ("SW2", b["btn_boot"])):
    dd = ((refs[ref][0] - x) ** 2 + (refs[ref][1] - y) ** 2) ** 0.5
    print("  %s %s vs access hole: offset %.2f mm" % ("ok " if dd < 0.05 else "BAD", ref, dd)); ok &= dd < 0.05
for k in lay["keys"]:
    r = refs["K%d%d" % (k["row"], k["col"])]
    assert abs(r[0] - k["x"]) < 0.01 and abs(r[1] - k["y"]) < 0.01
print("  ok  all %d switch positions match the plate cut-outs" % len(lay["keys"]))
sys.exit(0 if ok else 1)
