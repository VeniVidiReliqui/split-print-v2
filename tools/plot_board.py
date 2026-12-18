#!/usr/bin/env python3
"""Plot a board dump (see dump_board.py):  plot_board.py dump.json out.png [x0 y0 x1 y1] [--labels]
Tracks, pads, vias and filled local zones are drawn to scale (F.Cu red, B.Cu blue)."""
import json, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle, Polygon as MPoly
args = [a for a in sys.argv[1:] if not a.startswith("--")]
d = json.load(open(args[0]))
win = [float(v) for v in args[2:6]] if len(args) >= 6 else None
fig, ax = plt.subplots(figsize=(14, 14 if win else 10))
def near(x, y):
    return win is None or (win[0] - 3 <= x <= win[2] + 3 and win[1] - 3 <= y <= win[3] + 3)
for znet, front, poly in d.get("zones", []):
    if poly and any(near(x, y) for x, y in poly):
        ax.add_patch(MPoly(poly, closed=True, color=("#ff9090" if front else "#90a8ff"), alpha=0.35, lw=0))
for p in d["pads"]:
    if not near(p[0], p[1]): continue
    npth = p[8] > 0 and not p[4]
    c = "#909090" if npth else ("#40a040" if p[4] == "GND" else "#c09000")
    ax.add_patch(Rectangle((p[0], p[1]), p[2], p[3], color=c, alpha=0.55 if not npth else 0.3))
    if "--labels" in sys.argv and p[4]:
        ax.text(p[0] + p[2] / 2, p[1] + p[3] / 2, p[4], fontsize=4, ha="center", va="center")
for t in d["tracks"]:
    if not (near(t[0], t[1]) or near(t[2], t[3])): continue
    col = "#d04040" if t[5] else "#3060d0"
    ax.plot([t[0], t[2]], [t[1], t[3]], color=col, alpha=0.7, solid_capstyle="round", lw=0)   # placeholder for limits
    import math
    dx, dy = t[2] - t[0], t[3] - t[1]
    L = math.hypot(dx, dy) or 1e-9
    nx, ny = -dy / L * t[4] / 2, dx / L * t[4] / 2
    ax.add_patch(MPoly([(t[0] + nx, t[1] + ny), (t[2] + nx, t[3] + ny), (t[2] - nx, t[3] - ny), (t[0] - nx, t[1] - ny)],
                       closed=True, color=col, alpha=0.7, lw=0))
    for x, y in ((t[0], t[1]), (t[2], t[3])):
        ax.add_patch(Circle((x, y), t[4] / 2, color=col, alpha=0.7, lw=0))
for v in d["vias"]:
    if near(v[0], v[1]): ax.add_patch(Circle((v[0], v[1]), v[2] / 2, color="k", alpha=0.6))
for e in d["edge"]:
    ax.plot([e[0], e[2]], [e[1], e[3]], "k-", lw=1)
if "--labels" in sys.argv:
    for r in d["refs"]:
        if near(r[1], r[2]): ax.text(r[1], r[2], r[0], fontsize=6, color="purple", ha="center")
if win: ax.set_xlim(win[0], win[2]); ax.set_ylim(win[3], win[1])
else: ax.autoscale(); ax.invert_yaxis()
ax.set_aspect("equal"); fig.tight_layout(); fig.savefig(args[1], dpi=80)
