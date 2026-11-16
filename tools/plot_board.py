#!/usr/bin/env python3
"""Plot a board dump (see dump_board.py):  plot_board.py dump.json out.png [x0 y0 x1 y1] [--labels]"""
import json, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection, PatchCollection
from matplotlib.patches import Rectangle, Circle
args = [a for a in sys.argv[1:] if not a.startswith("--")]
d = json.load(open(args[0]))
win = [float(v) for v in args[2:6]] if len(args) >= 6 else None
fig, ax = plt.subplots(figsize=(16, 12))
def inwin(x, y):
    return win is None or (win[0] - 3 <= x <= win[2] + 3 and win[1] - 3 <= y <= win[3] + 3)
scale = (16 * 72) / ((win[2] - win[0]) if win else 170.0)   # points per mm
for front, col in ((True, "#d04040"), (False, "#3060d0")):
    segs = [[(t[0], t[1]), (t[2], t[3])] for t in d["tracks"] if t[5] == front and (inwin(t[0], t[1]) or inwin(t[2], t[3]))]
    w = [t[4] * scale for t in d["tracks"] if t[5] == front and (inwin(t[0], t[1]) or inwin(t[2], t[3]))]
    ax.add_collection(LineCollection(segs, linewidths=w, colors=col, alpha=0.75, capstyle="round"))
for p in d["pads"]:
    if not inwin(p[0], p[1]): continue
    npth = p[8] > 0 and not p[4] and p[5].endswith(".")
    c = "#909090" if npth else ("#40a040" if p[4] == "GND" else "#c09000")
    ax.add_patch(Rectangle((p[0], p[1]), p[2], p[3], color=c, alpha=0.55 if not npth else 0.3))
    if "--labels" in sys.argv and p[4]:
        ax.text(p[0] + p[2] / 2, p[1] + p[3] / 2, p[4], fontsize=4, ha="center", va="center")
for v in d["vias"]:
    if inwin(v[0], v[1]): ax.add_patch(Circle((v[0], v[1]), v[2] / 2, color="k", alpha=0.6))
ax.add_collection(LineCollection([[(e[0], e[1]), (e[2], e[3])] for e in d["edge"]], colors="k", linewidths=1))
if "--labels" in sys.argv:
    for r in d["refs"]:
        if inwin(r[1], r[2]): ax.text(r[1], r[2], r[0], fontsize=6, color="purple", ha="center")
if win: ax.set_xlim(win[0], win[2]); ax.set_ylim(win[3], win[1])
else: ax.autoscale(); ax.invert_yaxis()
ax.set_aspect("equal"); fig.tight_layout(); fig.savefig(args[1], dpi=75)
