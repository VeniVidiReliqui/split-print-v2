#!/usr/bin/env python3
"""
Write the assembly BOM (JLCPCB format) for one board and convert a kicad-cli
position file into a JLCPCB CPL file.

    make_bom.py 60 left out_dir [kicad_pos.csv]
"""
import collections, csv, json, os, sys
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "pcb"))
import circuit as C  # noqa: E402

variant, hand, outdir = sys.argv[1:4]
lay = json.load(open(os.path.join(ROOT, "layout", "generated", "%s_%s.json" % (variant, hand))))
name = "split_print_v2_%s_%s" % (variant, hand)
groups = collections.OrderedDict()
for p in C.parts(lay["rows"], hand):
    if p.get("no_bom"):
        continue
    groups.setdefault((p["value"], C.LIB[p["fp"]][1]), []).append(p["ref"])
groups[("1N4148W", C.LIB["SOD123"][1])] = ["DK%d%d" % (k["row"], k["col"]) for k in lay["keys"]]
os.makedirs(outdir, exist_ok=True)
with open(os.path.join(outdir, name + "_bom_jlcpcb.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #", "Qty", "Description", "MPN"])
    for (value, fp), refs in groups.items():
        desc, mpn, lcsc = C.PARTS[value]
        w.writerow([value, ",".join(refs), fp, lcsc, len(refs), desc, mpn])
placed = {r for refs in groups.values() for r in refs}
if len(sys.argv) > 4:
    rows = list(csv.DictReader(open(sys.argv[4])))
    with open(os.path.join(outdir, name + "_cpl_jlcpcb.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        n = 0
        for r in rows:
            if r["Ref"] in placed:
                w.writerow([r["Ref"], r["PosX"] + "mm", r["PosY"] + "mm", "Bottom" if r["Side"].lower().startswith("b") else "Top", r["Rot"]])
                n += 1
    missing = placed - {r["Ref"] for r in rows}
    print("  %s: BOM %d lines / %d parts, CPL %d placements%s" % (name, len(groups), len(placed), n,
          ("  MISSING FROM CPL: %s" % sorted(missing)) if missing else ""))
