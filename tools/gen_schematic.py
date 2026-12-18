#!/usr/bin/env python3
"""
Generate a KiCad schematic for one board from pcb/circuit.py and the layout:

    python3 tools/gen_schematic.py 60 left
    -> pcb/out/60_left/split_print_v2_60_left.kicad_sch   (next to the .kicad_pcb / .kicad_pro)

Every part uses the stock KiCad library symbol, with the same reference, value and
footprint as on the PCB.  Connections are made with one global label per pin (the
label text is the net name); unused pins get a no-connect flag.  The key matrix is
drawn as a grid of switch + diode cells.

The schematic exists so that the design can be ERC-checked and reviewed pin by pin
against the symbols' pin names; tools/check_netlist.py then proves that its netlist
is identical to the PCB's.  Pure Python - needs only the KiCad symbol libraries.
"""
import json
import os
import sys
import uuid

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "pcb"))
sys.path.insert(0, os.path.join(ROOT, "layout"))
import circuit as C  # noqa: E402

SYMDIR = os.environ.get("KICAD10_SYMBOL_DIR", "/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols")
G = 1.27                      # schematic grid
PAGE = ("A2", 594.0, 420.0)


# ---------------------------------------------------------------- s-expressions
class Q(str):
    """a quoted string token"""


def parse(text):
    pos, n, stack, cur = 0, len(text), [], None
    while pos < n:
        ch = text[pos]
        if ch == "(":
            new = []
            if cur is not None:
                cur.append(new)
                stack.append(cur)
            cur = new
            pos += 1
        elif ch == ")":
            done = cur
            cur = stack.pop() if stack else None
            pos += 1
            if cur is None:
                return done
        elif ch == '"':
            out, pos = [], pos + 1
            while text[pos] != '"':
                if text[pos] == "\\":
                    out.append(text[pos:pos + 2])
                    pos += 2
                else:
                    out.append(text[pos])
                    pos += 1
            cur.append(Q("".join(out)))
            pos += 1
        elif ch.isspace():
            pos += 1
        else:
            end = pos
            while end < n and not text[end].isspace() and text[end] not in "()":
                end += 1
            cur.append(text[pos:end])
            pos = end
    raise ValueError("unbalanced s-expression")


def dump(e, depth=0):
    if isinstance(e, Q):
        return '"%s"' % e
    if not isinstance(e, list):
        return str(e)
    if all(not isinstance(c, list) for c in e):
        return "(" + " ".join(dump(c) for c in e) + ")"
    pad = "\n" + "\t" * (depth + 1)
    return "(" + dump(e[0]) + "".join((pad if isinstance(c, list) else " ") + dump(c, depth + 1) for c in e[1:]) + \
        "\n" + "\t" * depth + ")"


def find(e, key):
    return [c for c in e if isinstance(c, list) and c and c[0] == key]


# ---------------------------------------------------------------- symbol libraries
_libs = {}


def lib(name):
    if name not in _libs:
        tree = parse(open(os.path.join(SYMDIR, name + ".kicad_sym")).read())
        _libs[name] = {str(s[1]): s for s in find(tree, "symbol")}
    return _libs[name]


def flat_symbol(libname, name):
    """Library symbol with any `extends` chain resolved, renamed to 'lib:name' for embedding."""
    import copy
    sym = copy.deepcopy(lib(libname)[name])
    ext = find(sym, "extends")
    if ext:
        parent = flat_symbol(libname, str(ext[0][1]))
        pname = str(ext[0][1])
        props = {str(p[1]): p for p in find(sym, "property")}
        out = []
        for c in parent:
            if isinstance(c, list) and c[0] == "property" and str(c[1]) in props:
                out.append(props.pop(str(c[1])))
            elif isinstance(c, list) and c[0] == "symbol":
                c[1] = Q(name + str(c[1])[len(pname):])
                out.append(c)
            else:
                out.append(c)
        out[1] = Q(name)
        sym = out
    else:
        sym[1] = Q(name)
    return sym


def embed(libname, name):
    s = flat_symbol(libname, name)
    s[1] = Q("%s:%s" % (libname, name))
    return s


_pins = {}


def sym_pins(libname, name):
    if (libname, name) not in _pins:
        _pins[(libname, name)] = _sym_pins(libname, name)
    return _pins[(libname, name)]


def _sym_pins(libname, name):
    pins = []
    for unit in find(flat_symbol(libname, name), "symbol"):
        for p in find(unit, "pin"):
            at = find(p, "at")[0]
            pins.append(dict(type=p[1], x=float(at[1]), y=float(at[2]), ang=int(float(at[3])),
                             name=str(find(p, "name")[0][1]), num=str(find(p, "number")[0][1])))
    return pins


# ---------------------------------------------------------------- schematic builder
def snap(v):
    return round(round(v / G) * G, 4)


def rot(px, py, a):
    """library pin offset (y up) -> schematic offset (y down) for a symbol rotated a degrees"""
    return {0: (px, -py), 90: (-py, -px), 180: (-px, py), 270: (py, px)}[a]


class Sheet:
    def __init__(self, project):
        self.project = project
        self.root = self.uid("root")
        self.items, self.libsyms, self.count = [], {}, 0

    def uid(self, *key):
        return str(uuid.uuid5(uuid.NAMESPACE_URL, "split-print-v2/%s/%s" % (self.project, "/".join(map(str, key)))))

    def nid(self):
        self.count += 1
        return self.uid("item", self.count)

    @staticmethod
    def font(size=1.27, hide=False, justify=None, bold=False):
        f = ["font", ["size", size, size]] + ([["bold", "yes"]] if bold else [])
        e = ["effects", f]
        if justify:
            e.append(["justify"] + justify.split())
        if hide:
            e.append(["hide", "yes"])
        return e

    def label(self, net, x, y, ang):
        self.items.append(["global_label", Q(net), ["shape", "passive"], ["at", x, y, ang],
                           self.font(justify="right" if ang in (180, 270) else "left"), ["uuid", Q(self.nid())],
                           ["property", Q("Intersheetrefs"), Q("${INTERSHEET_REFS}"), ["at", 0, 0, 0],
                            self.font(hide=True)]])

    def no_connect(self, x, y):
        self.items.append(["no_connect", ["at", x, y], ["uuid", Q(self.nid())]])

    def wire(self, x0, y0, x1, y1):
        self.items.append(["wire", ["pts", ["xy", x0, y0], ["xy", x1, y1]],
                           ["stroke", ["width", 0], ["type", "default"]], ["uuid", Q(self.nid())]])

    def text(self, s, x, y, size=2.54):
        self.items.append(["text", Q(s), ["exclude_from_sim", "no"], ["at", x, y, 0],
                           self.font(size, justify="left bottom", bold=True), ["uuid", Q(self.nid())]])

    def place(self, libname, name, ref, value, x, y, a=0, nets=None, footprint="", fields=None,
              ref_at=None, val_at=None, on_board=True, in_bom=True):
        """Place a symbol; label every pin that has a net, flag the rest no-connect.
        Returns {pin number: (x, y)}."""
        key = "%s:%s" % (libname, name)
        if key not in self.libsyms:
            self.libsyms[key] = embed(libname, name)
        x, y = snap(x), snap(y)
        pins = sym_pins(libname, name)
        ref_at = ref_at or (x, y - 3.0)
        val_at = val_at or (x, y + 3.0)
        fa = 90 if a in (90, 270) else 0      # field angle is relative to the symbol: keeps the text horizontal
        s = ["symbol", ["lib_id", Q(key)], ["at", x, y, a], ["unit", 1], ["exclude_from_sim", "no"],
             ["in_bom", "yes" if in_bom else "no"], ["on_board", "yes" if on_board else "no"], ["dnp", "no"],
             ["uuid", Q(self.uid("sym", ref))],
             ["property", Q("Reference"), Q(ref), ["at", ref_at[0], ref_at[1], fa], self.font()],
             ["property", Q("Value"), Q(value), ["at", val_at[0], val_at[1], fa], self.font()],
             ["property", Q("Footprint"), Q(footprint), ["at", x, y, 0], self.font(hide=True)],
             ["property", Q("Datasheet"), Q("~"), ["at", x, y, 0], self.font(hide=True)]]
        for k, v in (fields or {}).items():
            s.append(["property", Q(k), Q(v), ["at", x, y, 0], self.font(hide=True)])
        where = {}
        for p in pins:
            s.append(["pin", Q(p["num"]), ["uuid", Q(self.uid("pin", ref, p["num"]))]])
            dx, dy = rot(p["x"], p["y"], a)
            px, py = round(x + dx, 4), round(y + dy, 4)
            where[p["num"]] = (px, py)
            net = (nets or {}).get(p["num"])
            if net is False:            # connected by a wire drawn by the caller
                continue
            if net:
                # the label points away from the symbol body
                self.label(net, px, py, (p["ang"] + a + 180) % 360)
            elif nets is not None and p["type"] != "no_connect":
                self.no_connect(px, py)
        s.append(["instances", ["project", Q(self.project),
                                ["path", Q("/" + self.root), ["reference", Q(ref)], ["unit", 1]]]])
        self.items.append(s)
        return where

    def write(self, path, title, rev):
        doc = ["kicad_sch", ["version", 20250114], ["generator", Q("split_print_v2_gen_schematic")],
               ["generator_version", Q("9.0")], ["uuid", Q(self.root)], ["paper", Q(PAGE[0])],
               ["title_block", ["title", Q(title)], ["rev", Q(rev)],
                ["comment", 1, Q("Generated by tools/gen_schematic.py from pcb/circuit.py - do not edit by hand")]],
               ["lib_symbols"] + [self.libsyms[k] for k in sorted(self.libsyms)]]
        # de-duplicate labels / no-connects that land on the same point (stacked pins)
        seen, items = set(), []
        for it in self.items:
            if it[0] in ("global_label", "no_connect"):
                at = find(it, "at")[0]
                k = (it[0], str(it[1]) if it[0] == "global_label" else "", at[1], at[2])
                if k in seen:
                    continue
                seen.add(k)
            items.append(it)
        doc += items
        doc += [["sheet_instances", ["path", Q("/"), ["page", Q("1")]]], ["embedded_fonts", "no"]]
        with open(path, "w") as f:
            f.write(dump(doc) + "\n")


# ---------------------------------------------------------------- page layout
GROUPS = [
    ("RP2350A microcontroller", ["U1"], 1),
    ("Handedness strap, expansion header", ["R12", "J3"], 1),
    ("Reset, SWD test pads", ["R1", "SW1", "TP1", "TP2", "TP3"], 1),
    ("MCU supply decoupling (one 100 nF per supply pin group)",
     ["C10", "C11", "C12", "C13", "C14", "C15", "C16", "C17", "C18", "C19"], 2),
    ("Core regulator: VREG_VIN -> 3.3 uH -> +1V1", ["C6", "L1", "C7", "R3", "C9"], 2),
    ("12 MHz crystal", ["Y1", "R2", "C4", "C5"], 2),
    ("QSPI flash, BOOT button", ["U2", "C3", "R4", "SW2"], 2),
    ("USB-C to the computer (J1)", ["J1", "R5", "R6", "U4", "R7", "R8"], 3),
    ("Power: fuse, reverse-feed diode, 3.3 V LDO, VBUS sense", ["F1", "D1", "U3", "C1", "C2", "R10", "R11"], 3),
    ("Link to the other half (J2): two data lines on D+/D-", ["J2", "U5", "R13", "R14", "R15", "R16"], 3),
    ("LINK power: 5 V out only to a sink (CC pull-down), never into a source", ["Q1", "R17", "Q2", "R18", "R19", "R20", "R21"], 2),
]
HORIZONTAL = {"R0402", "C0402", "C0805", "L2016", "F1206"}      # 2-pin vertical symbols drawn rotated 90
MARGIN_X, MARGIN_Y, TITLE_H, GROUP_GAP = 18.0, 18.0, 8.0, 6.0


def cell_for(part):
    """Return (w, h, draw(sheet, x0, y0)) for one controller-block part."""
    libname, name = part.get("symbol") or C.SYMBOL[part["fp"]]
    a = 90 if (part["fp"] in HORIZONTAL or (libname == "Device" and name in ("R", "C", "L", "Polyfuse"))) else 0
    pins = sym_pins(libname, name)
    nets = dict(part["nets"])
    if name == "Crystal_GND24":
        nets.setdefault("4", nets.get("2"))
    pts = [rot(p["x"], p["y"], a) + ((p["ang"] + a + 180) % 360, nets.get(p["num"])) for p in pins]
    m = {0: 5.0, 90: 5.0, 180: 5.0, 270: 5.0}
    for _x, _y, ang, net in pts:
        if net:
            m[ang] = max(m[ang], 7.0 + 1.15 * len(net))
    minx, maxx = min(p[0] for p in pts), max(p[0] for p in pts)
    miny, maxy = min(p[1] for p in pts), max(p[1] for p in pts)
    left, right = m[180], m[0]
    top, bottom = max(m[90], 7.5), max(m[270], 6.5)      # label angle 90 = upwards
    if len(pins) > 4:
        top, left = max(top, 10.0), max(left, 12.0)        # room for reference / value above-left
    if len(pins) == 1:
        left, right = 12.0, 12.0
    w, h = (maxx - minx) + left + right, (maxy - miny) + top + bottom
    lcsc = C.PARTS.get(part["value"], ("", "", ""))

    def draw(sh, x0, y0):
        x, y = snap(x0 + left - minx), snap(y0 + top - miny)
        big = len(pins) > 4
        if big:
            ref_at, val_at = (x + minx - 2, y + miny - 7.6), (x + minx - 2, y + miny - 5.2)
        elif len(pins) == 2:
            ref_at, val_at = (x, y - 2.6), (x, y + 2.8)
        else:                                  # crystal, test point, header: text above the symbol
            ref_at, val_at = (x - 5.0, y + miny - 4.6), (x + 5.0, y + miny - 4.6)
        sh.place(libname, name, part["ref"], part["value"], x, y, a, nets,
                 footprint="%s:%s" % C.LIB[part["fp"]],
                 fields={"MPN": lcsc[1], "LCSC": lcsc[2]} if lcsc[1] else None,
                 ref_at=ref_at, val_at=val_at,
                 in_bom=not part.get("no_bom"))
    return snap(w + 4), snap(h + 3), draw


def build(variant, hand):
    lay = json.load(open(os.path.join(ROOT, "layout", "generated", "%s_%s.json" % (variant, hand))))
    name = "split_print_v2_%s_%s" % (variant, hand)
    sh = Sheet(name)
    parts = {p["ref"]: p for p in C.parts(lay["rows"], hand)}
    used = set()

    # controller block: groups are stacked in page columns
    colx = {1: MARGIN_X, 2: 132.0, 3: 352.0}
    coly = {1: MARGIN_Y, 2: MARGIN_Y, 3: MARGIN_Y}
    colw = {1: 108.0, 2: 214.0, 3: 226.0}
    for title, refs, col in GROUPS:
        x0, y0 = colx[col], coly[col]
        sh.text(title, x0, y0 + 4.0)
        x, y, rowh = x0, y0 + TITLE_H, 0.0
        for ref in refs:
            w, h, draw = cell_for(parts[ref])
            if x + w > x0 + colw[col] and x > x0:
                x, y, rowh = x0, y + rowh, 0.0
            draw(sh, x, y)
            used.add(ref)
            x, rowh = x + w, max(rowh, h)
        coly[col] = y + rowh + GROUP_GAP
    assert used == set(parts), set(parts) - used

    # ERC power flags: nets that feed power-input pins only through passive parts
    x0, y0 = colx[3], coly[3]
    sh.text("Power flags (for ERC)", x0, y0 + 4.0)
    for i, net in enumerate(C.PWR_FLAG_NETS):
        fx, fy = snap(x0 + 8 + i * 22), snap(y0 + TITLE_H + 8)
        sh.place("power", "PWR_FLAG", "#FLG%02d" % (i + 1), "PWR_FLAG", fx, fy, 0, {"1": net},
                 ref_at=(fx, fy - 5), val_at=(fx, fy - 3), on_board=False, in_bom=False)
        for it in sh.items[-1]:
            if isinstance(it, list) and it[0] == "property" and str(it[1]) == "Reference":
                it[-1] = sh.font(hide=True)
    # mounting holes (beside the power flags)
    x0 = colx[3] + 142
    sh.text("Mounting holes (M2, 2.4 mm NPTH)", x0, y0 + 4.0)
    for i, h in enumerate(lay["holes"]):
        hx, hy = snap(x0 + 6 + i * 17), snap(y0 + TITLE_H + 8)
        sh.place("Mechanical", "MountingHole", h["name"], "M2", hx, hy, 0, {},
                 footprint="split_print_v2:MountingHole_M2_2.4mm", ref_at=(hx, hy - 4), val_at=(hx, hy + 4), in_bom=False)
    coly[3] = y0 + TITLE_H + 30 + GROUP_GAP

    # key matrix: bottom left, under columns 1 and 2
    rows, cw, chh = lay["rows"], 38.1, 20.32
    x0, y0 = colx[1], max(coly[1], coly[2]) + 2
    limits = (y0 + 16 + rows * chh, coly[3])
    assert limits[0] < PAGE[2] - 12 and limits[1] < PAGE[2] - 45, ("schematic does not fit the page", limits)
    sh.text("Key matrix: COLn - switch - diode >| - ROWm  (COL2ROW).  Krc / DKrc: r = matrix row, c = matrix column",
            x0, y0 + 4.0)
    sh.text("Every switch position carries both a Kailh MX and a Kailh Choc v1 hot-swap socket, wired in parallel.",
            x0, y0 + 8.5, 1.6)
    for k in lay["keys"]:
        r, c = k["row"], k["col"]
        sx, sy = snap(x0 + c * cw + 24), snap(y0 + 16 + r * chh + 5)
        sh.place("Switch", "SW_Push", "K%d%d" % (r, c), "MX/Choc", sx, sy, 0, {"1": "COL%d" % c, "2": False},
                 footprint="split_print_v2:SW_MX_Choc_Hotswap", ref_at=(sx, sy - 6.2), val_at=(sx, sy - 4.2),
                 )
        dx, dy = snap(sx + 1.27), snap(sy + 7.62)
        sh.place("Device", "D", "DK%d%d" % (r, c), "1N4148W", dx, dy, 0, {"1": "ROW%d" % r, "2": False},
                 footprint="Diode_SMD:D_SOD-123", fields={"MPN": C.PARTS["1N4148W"][1], "LCSC": C.PARTS["1N4148W"][2]},
                 ref_at=(dx, dy + 3.2), val_at=(dx + 12, dy + 3.2))
        sh.wire(sx + 5.08, sy, sx + 5.08, dy)            # switch pin 2 -> diode anode
    outdir = os.environ.get("SCHEMATIC_OUTDIR") or os.path.join(ROOT, "pcb", "out", "%s_%s" % (variant, hand))
    os.makedirs(outdir, exist_ok=True)
    # project library tables, so the project opens (and ERC runs) without any global KiCad setup
    symlibs = sorted({k.split(":")[0] for k in sh.libsyms})
    with open(os.path.join(outdir, "sym-lib-table"), "w") as f:
        f.write("(sym_lib_table\n  (version 7)\n" + "".join(
            '  (lib (name "%s")(type "KiCad")(uri "${KICAD10_SYMBOL_DIR}/%s.kicad_sym")(options "")(descr ""))\n' % (n, n)
            for n in symlibs) + ")\n")
    fplibs = sorted({v[0] for v in C.LIB.values()})
    with open(os.path.join(outdir, "fp-lib-table"), "w") as f:
        f.write("(fp_lib_table\n  (version 7)\n" + "".join(
            '  (lib (name "%s")(type "KiCad")(uri "${KICAD10_FOOTPRINT_DIR}/%s.pretty")(options "")(descr ""))\n' % (n, n)
            for n in fplibs) +
            '  (lib (name "split_print_v2")(type "KiCad")(uri "${KIPRJMOD}/../../split_print_v2.pretty")(options "")'
            '(descr "MX + Choc hot-swap switch position, M2 mounting hole"))\n)\n')
    path = os.path.join(outdir, name + ".kicad_sch")
    sh.write(path, "split-print v2  %s-key  %s half" % (variant, hand), "draft")
    print("wrote %s  (%d symbols)" % (os.path.relpath(path, ROOT), sum(1 for i in sh.items if i[0] == "symbol")))


if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2])
