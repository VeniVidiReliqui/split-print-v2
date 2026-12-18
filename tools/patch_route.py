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

GRID = 0.025
CLEAR = 0.15
TRACK_W = 0.13
VIA_D, VIA_DRILL = 0.6, 0.3
MARGIN = 0.012
EDGE_CLEAR = 0.5
HOLE_CLEAR = 0.25
WINDOW = 14.0         # search window margin around the two end points, mm
VIA_COST = 60.0
MIN_VIA_GAP = 1.0     # mm between two vias of one patch; closer pairs are smoothed out


def disc(r_cells):
    r = int(math.ceil(r_cells))
    return [(dx, dy) for dx in range(-r, r + 1) for dy in range(-r, r + 1) if dx * dx + dy * dy <= r_cells * r_cells]


def dilate(a, r_mm):
    """Binary dilation by a disc: row spans of the disc, each done as a running OR along x."""
    h, w = a.shape
    r = r_mm / GRID
    out = np.zeros_like(a)
    cache = {}
    for dy in range(-int(r), int(r) + 1):
        half = int(math.sqrt(r * r - dy * dy))
        if half not in cache:                       # horizontal dilation by +-half
            c = np.cumsum(np.pad(a, ((0, 0), (half + 1, half)), constant_values=False).astype(np.int32), axis=1)
            cache[half] = (c[:, 2 * half + 1:] - c[:, :w]) > 0
        row = cache[half]
        if dy >= 0:
            out[dy:, :] |= row[:h - dy, :]
        else:
            out[:h + dy, :] |= row[-dy:, :]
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
    ex = [e[k] for e in d["edge"] for k in (0, 2)]
    ey = [e[k] for e in d["edge"] for k in (1, 3)]
    x0, x1 = max(min(pa[0], pb[0]) - WINDOW, min(ex) - 1), min(max(pa[0], pb[0]) + WINDOW, max(ex) + 1)
    y0, y1 = max(min(pa[1], pb[1]) - WINDOW, min(ey) - 1), min(max(pa[1], pb[1]) + WINDOW, max(ey) + 1)
    # put the grid exactly on the target point: between 0.4 mm-pitch pads the free corridor
    # is only ~0.1 mm wide, and an off-grid pad centre would miss it
    x0 = pb[0] - math.ceil((pb[0] - x0) / GRID) * GRID
    y0 = pb[1] - math.ceil((pb[1] - y0) / GRID) * GRID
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
    for znet, front, poly in d.get("zones", []):           # filled local zones of other nets
        if znet == net or len(poly) < 3:
            continue
        xs, ys = [p[0] for p in poly], [p[1] for p in poly]
        if max(xs) < x0 or min(xs) > x1 or max(ys) < y0 or min(ys) > y1:
            continue
        from matplotlib.path import Path
        i0, j0 = W.ij(max(min(xs), x0), max(min(ys), y0))
        i1, j1 = W.ij(min(max(xs), x1), min(max(ys), y1))
        ii, jj = np.meshgrid(np.arange(i0, i1 + 1), np.arange(j0, j1 + 1))
        pts = np.column_stack([W.x0 + ii.ravel() * GRID, W.y0 + jj.ravel() * GRID])
        inside = Path(poly).contains_points(pts).reshape(ii.shape)
        cu[0 if front else 1][j0:j1 + 1, i0:i1 + 1] |= inside
    keep_out = dilate(holes, HOLE_CLEAR + TRACK_W / 2 + MARGIN) | dilate(edge, EDGE_CLEAR)
    blocked = [dilate(c, CLEAR + TRACK_W / 2 + MARGIN) | keep_out for c in cu]
    via_out = dilate(holes, HOLE_CLEAR + VIA_D / 2 + MARGIN) | dilate(edge, EDGE_CLEAR + VIA_D / 2)
    no_via = dilate(cu[0], CLEAR + VIA_D / 2 + MARGIN) | dilate(cu[1], CLEAR + VIA_D / 2 + MARGIN) | via_out

    global _blk
    _blk = blocked                                    # main() needs it to smooth via pairs
    layers_a = [0, 1] if la is None else [la]
    layers_b = [0, 1] if lb is None else [lb]
    si, sj = W.ij(*pa)
    ti, tj = W.ij(*pb)
    for L in (0, 1):                                  # the end points themselves are always usable
        blocked[L][sj, si] = False
        blocked[L][tj, ti] = False
    # flat arrays instead of dicts: long runs on the fine grid visit millions of cells
    w, h = W.w, W.h
    n = 2 * w * h
    came = np.full(n, -2, np.int32)                   # -2 unvisited, -1 start, else predecessor index
    best = np.full(n, np.inf, np.float32)
    blk = [b.ravel() for b in blocked]
    nov = no_via.ravel()
    goal = {(L * h + tj) * w + ti for L in layers_b}
    openq = []
    for L in layers_a:
        k = (L * h + sj) * w + si
        best[k] = 0.0
        openq.append((0.0, 0.0, k, -1))
    moves = [(1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
             (1, 1, 1.4142), (1, -1, 1.4142), (-1, 1, 1.4142), (-1, -1, 1.4142)]
    hyp = math.hypot
    while openq:
        f, g, k, prev = heapq.heappop(openq)
        if came[k] != -2:
            continue
        came[k] = prev
        if k in goal:
            path = []
            while k != -1:
                L, r = divmod(k, w * h)
                j, i = divmod(r, w)
                path.append((i, j, L))
                k = came[k]
            return W, path[::-1]
        L, r = divmod(k, w * h)
        j, i = divmod(r, w)
        bl = blk[L]
        for di, dj, c in moves:
            ni, nj = i + di, j + dj
            if not (0 <= ni < w and 0 <= nj < h):
                continue
            r2 = nj * w + ni
            if bl[r2] or (di and dj and (bl[j * w + ni] or bl[nj * w + i])):
                continue
            k2 = L * w * h + r2
            ng = g + c
            if came[k2] == -2 and ng < best[k2]:
                best[k2] = ng
                heapq.heappush(openq, (ng + 1.3 * hyp(ni - ti, nj - tj), ng, k2, k))
        if not nov[r] and not blk[1 - L][r]:
            k2 = (1 - L) * w * h + r
            ng = g + VIA_COST
            if came[k2] == -2 and ng < best[k2]:
                best[k2] = ng
                heapq.heappush(openq, (ng + 1.3 * hyp(i - ti, j - tj), ng, k2, k))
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
        # the grid is anchored on the second end point: make that the fine-pitch MCU pin, if any
        if " of U1 " in a["description"] and " of U1 " not in b["description"]:
            a, b = b, a
        net = re.search(r"\[([^\]]+)\]", a["description"]).group(1)
        pa, pb = (a["pos"]["x"], a["pos"]["y"]), (b["pos"]["x"], b["pos"]["y"])
        W, path = route(d, net, pa, layer_of(a["description"]), pb, layer_of(b["description"]))
        if path is None:
            print("  patch: NO PATH for %s  %s -> %s" % (net, pa, pb))
            continue
        # a via pair closer than MIN_VIA_GAP (hop to the other layer and straight back) is
        # pointless and too close to drill: stay on the first layer between them instead
        layers = [L for (_i, _j, L) in path]
        changes = [k for k in range(1, len(path)) if layers[k] != layers[k - 1]]
        for a_, b_ in zip(changes, changes[1:]):
            if math.hypot(path[a_][0] - path[b_][0], path[a_][1] - path[b_][1]) * GRID < MIN_VIA_GAP:
                keep = path[a_ - 1][2]
                if all(not _blk[keep][path[k][1], path[k][0]] for k in range(a_, b_)):
                    for k in range(a_, b_):
                        path[k] = (path[k][0], path[k][1], keep)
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
    py = lambda v: v.item() if hasattr(v, "item") else v        # numpy scalars -> plain Python  # noqa: E731
    patch = {k: [[py(v) for v in row] for row in rows] for k, rows in patch.items()}
    json.dump(patch, open(sys.argv[3], "w"))


if __name__ == "__main__":
    main()
