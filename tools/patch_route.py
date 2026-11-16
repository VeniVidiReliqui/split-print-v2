#!/usr/bin/env python3
"""
Finish the few connections the autorouter gives up on.

    patch_route.py dump.json drc.json patch.json

Reads a board dump (tools/dump_board.py) and a kicad-cli DRC report, and for
every unconnected (non-zone) pair runs a small 2-layer grid A* search between
the two reported points, keeping the net-class clearance from all other copper,
holes and the board edge.  Writes the new tracks/vias to patch.json, which
`generate_pcb.py patch` adds to the board.  Needs numpy.
"""
import heapq
import json
import math
import re
import sys

import numpy as np

GRID = 0.05
CLEAR = 0.15
TRACK_W = 0.13
VIA_D, VIA_DRILL = 0.6, 0.3
MARGIN = 0.03
EDGE_CLEAR = 0.5
HOLE_CLEAR = 0.25
WINDOW = 9.0          # search window margin around the two end points, mm
VIA_COST = 25.0


def disc(r_cells):
    r = int(math.ceil(r_cells))
    return [(dx, dy) for dx in range(-r, r + 1) for dy in range(-r, r + 1) if dx * dx + dy * dy <= r_cells * r_cells]


def dilate(a, r_mm):
    out = np.zeros_like(a)
    h, w = a.shape
    for dx, dy in disc(r_mm / GRID):
        ys, yd = (slice(0, h - dy), slice(dy, h)) if dy >= 0 else (slice(-dy, h), slice(0, h + dy))
        xs, xd = (slice(0, w - dx), slice(dx, w)) if dx >= 0 else (slice(-dx, w), slice(0, w + dx))
        out[yd, xd] |= a[ys, xs]
    return out


class Win:
    def __init__(self, x0, y0, x1, y1):
        self.x0, self.y0 = x0, y0
        self.w = int(round((x1 - x0) / GRID)) + 1
        self.h = int(round((y1 - y0) / GRID)) + 1

    def ij(self, x, y):
        return int(round((x - self.x0) / GRID)), int(round((y - self.y0) / GRID))

    def xy(self, i, j):
        return round(self.x0 + i * GRID, 4), round(self.y0 + j * GRID, 4)

    def rect(self, a, x, y, w, h):
        i0, j0 = self.ij(x, y)
        i1, j1 = self.ij(x + w, y + h)
        a[max(j0, 0):max(j1 + 1, 0), max(i0, 0):max(i1 + 1, 0)] = True

    def seg(self, a, x0, y0, x1, y1, half):
        n = max(1, int(math.hypot(x1 - x0, y1 - y0) / (GRID * 0.5)))
        r = max(half, GRID * 0.5)
        for k in range(n + 1):
            t = k / n
            self.rect(a, x0 + (x1 - x0) * t - r, y0 + (y1 - y0) * t - r, 2 * r, 2 * r)


def route(d, net, pa, la, pb, lb):
    x0, x1 = min(pa[0], pb[0]) - WINDOW, max(pa[0], pb[0]) + WINDOW
    y0, y1 = min(pa[1], pb[1]) - WINDOW, max(pa[1], pb[1]) + WINDOW
    W = Win(x0, y0, x1, y1)
    cu = [np.zeros((W.h, W.w), bool), np.zeros((W.h, W.w), bool)]     # 0 = F.Cu, 1 = B.Cu : other-net copper
    holes = np.zeros((W.h, W.w), bool)
    edge = np.zeros((W.h, W.w), bool)
    for p in d["pads"]:
        x, y, w, h, pnet, _name, onf, onb, drill = p
        if x > x1 or y > y1 or x + w < x0 or y + h < y0:
            continue
        if drill > 0 and not pnet:                    # NPTH
            W.rect(holes, x, y, w, h)
            continue
        if pnet == net:
            continue
        if onf:
            W.rect(cu[0], x, y, w, h)
        if onb:
            W.rect(cu[1], x, y, w, h)
    for t in d["tracks"]:
        if t[6] != net:
            W.seg(cu[0 if t[5] else 1], t[0], t[1], t[2], t[3], t[4] / 2)
    for v in d["vias"]:
        if v[3] != net:
            for a in cu:
                W.rect(a, v[0] - v[2] / 2, v[1] - v[2] / 2, v[2], v[2])
    for e in d["edge"]:
        W.seg(edge, e[0], e[1], e[2], e[3], 0.0)
    keep_out = dilate(holes, HOLE_CLEAR + TRACK_W / 2 + MARGIN) | dilate(edge, EDGE_CLEAR)
    blocked = [dilate(c, CLEAR + TRACK_W / 2 + MARGIN) | keep_out for c in cu]
    via_out = dilate(holes, HOLE_CLEAR + VIA_D / 2 + MARGIN) | dilate(edge, EDGE_CLEAR + VIA_D / 2)
    no_via = dilate(cu[0], CLEAR + VIA_D / 2 + MARGIN) | dilate(cu[1], CLEAR + VIA_D / 2 + MARGIN) | via_out

    layers_a = [0, 1] if la is None else [la]
    layers_b = [0, 1] if lb is None else [lb]
    si, sj = W.ij(*pa)
    ti, tj = W.ij(*pb)
    for L in (0, 1):                                  # the end points themselves are always usable
        blocked[L][sj, si] = False
        blocked[L][tj, ti] = False
    goal = {(ti, tj, L) for L in layers_b}
    openq = [(0.0, 0.0, si, sj, L, None) for L in layers_a]
    came, best = {}, {}
    moves = [(1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
             (1, 1, 1.4142), (1, -1, 1.4142), (-1, 1, 1.4142), (-1, -1, 1.4142)]
    while openq:
        f, g, i, j, L, prev = heapq.heappop(openq)
        key = (i, j, L)
        if key in came:
            continue
        came[key] = prev
        if key in goal:
            path = []
            while key is not None:
                path.append(key)
                key = came[key]
            return W, path[::-1]
        for di, dj, c in moves:
            ni, nj = i + di, j + dj
            if not (0 <= ni < W.w and 0 <= nj < W.h) or blocked[L][nj, ni]:
                continue
            if di and dj and (blocked[L][j, ni] or blocked[L][nj, i]):
                continue
            ng = g + c
            k2 = (ni, nj, L)
            if k2 not in came and ng < best.get(k2, 1e18):
                best[k2] = ng
                heapq.heappush(openq, (ng + math.hypot(ni - ti, nj - tj), ng, ni, nj, L, key))
        if not no_via[j, i] and not blocked[1 - L][j, i]:
            k2 = (i, j, 1 - L)
            ng = g + VIA_COST
            if k2 not in came and ng < best.get(k2, 1e18):
                best[k2] = ng
                heapq.heappush(openq, (ng + math.hypot(i - ti, j - tj), ng, i, j, 1 - L, key))
    return W, None


def layer_of(desc):
    m = re.search(r" on ([FB])\.Cu", desc)
    if "PTH pad" in desc or "Via" in desc or not m:
        return None
    return 0 if m.group(1) == "F" else 1


def main():
    d = json.load(open(sys.argv[1]))
    drc = json.load(open(sys.argv[2]))
    patch = {"tracks": [], "vias": []}
    for u in drc.get("unconnected_items", []):
        a, b = u["items"][:2]
        if "Zone" in a["description"] or "Zone" in b["description"]:
            continue
        net = re.search(r"\[([^\]]+)\]", a["description"]).group(1)
        pa, pb = (a["pos"]["x"], a["pos"]["y"]), (b["pos"]["x"], b["pos"]["y"])
        W, path = route(d, net, pa, layer_of(a["description"]), pb, layer_of(b["description"]))
        if path is None:
            print("  patch: NO PATH for %s  %s -> %s" % (net, pa, pb))
            continue
        pts, nvia = [], 0
        cur_layer, run = path[0][2], [pa]
        for (i, j, L) in path[1:-1]:
            if L != cur_layer:
                x, y = run[-1]
                patch["vias"].append([x, y, VIA_D, VIA_DRILL, net])
                nvia += 1
                pts.append((cur_layer, run))
                cur_layer, run = L, [(x, y)]
            else:
                run.append(W.xy(i, j))
        if path[-1][2] != cur_layer:
            x, y = run[-1]
            patch["vias"].append([x, y, VIA_D, VIA_DRILL, net])
            nvia += 1
            pts.append((cur_layer, run))
            cur_layer, run = path[-1][2], [(x, y)]
        run.append(pb)
        pts.append((cur_layer, run))
        nseg = 0
        for L, run in pts:
            # merge collinear grid steps into segments
            out = [run[0]]
            for p, q in zip(run[1:], run[2:] + [None]):
                if q is None:
                    out.append(p)
                    break
                ax, ay = p[0] - out[-1][0], p[1] - out[-1][1]
                bx, by = q[0] - p[0], q[1] - p[1]
                if abs(ax * by - ay * bx) > 1e-6 or ax * bx + ay * by < 0:
                    out.append(p)
            for p, q in zip(out, out[1:]):
                if math.hypot(q[0] - p[0], q[1] - p[1]) > 1e-4:
                    patch["tracks"].append([p[0], p[1], q[0], q[1], TRACK_W, L == 0, net])
                    nseg += 1
            # the tracks just added are obstacles for the next connection
        d["tracks"] += [t for t in patch["tracks"] if t not in d["tracks"]]
        d["vias"] += [[v[0], v[1], v[2], v[4]] for v in patch["vias"] if [v[0], v[1], v[2], v[4]] not in d["vias"]]
        print("  patch: %-12s %d segments, %d vias" % (net, nseg, nvia))
    json.dump(patch, open(sys.argv[3], "w"))


if __name__ == "__main__":
    main()
