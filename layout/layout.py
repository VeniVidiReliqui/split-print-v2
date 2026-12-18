"""
split-print-v2 — shared layout geometry.

Single source of truth for key positions, the MCU block, mounting holes and
the stack-up.  Pure Python (runs under KiCad's bundled Python 3.9 as well as
the CAD environment).  `gen_layout.py` turns this into layout/generated/*.json,
which the PCB generator and the case generator both read.

Coordinate system: TOP VIEW, millimetres, x to the right, y DOWN (same as
KiCad).  Rotations are degrees CLOCKWISE as seen from the top.
The left half is defined explicitly; the right half is its mirror image
(x -> -x), except that chiral things (switch footprints, the MCU block) are
re-placed un-mirrored at the mirrored location.
"""
import math

U = 19.05            # key pitch (MX spacing; Choc switches use it too)
H = U / 2.0

# Column stagger, outer column -> inner column.  Positive = shifted up (away
# from the user).  Corne/Lily58-like.
STAGGER = [0.0, 0.0, 4.75, 7.125, 4.75, 2.375]
NCOLS = 6

# Every row, including the bottom one, is six keys in line with the columns
# (no thumb cluster).
VARIANTS = {
    "60": {"rows": 5},   # 6 x 5 = 30 per half
    "48": {"rows": 4},   # 6 x 4 = 24 per half
}
HANDS = ("left", "right")

# ---- board outline parameters -------------------------------------------
EDGE_MARGIN = 2.2    # PCB edge beyond the key cell boundary
ROUND_R = 3.0        # corner radius

# ---- MCU block (top-view coordinates relative to the block's top-left) ----
# A narrow strip beside the inner column.  Its right edge is the board edge.
BLOCK_W = 28.0
BLOCK_H = 66.0
BLOCK_GAP = 1.5      # gap between inner key column cell edge and the block
USB_HOST_X = 6.5     # J1: USB-C to the computer   (left port, seen from top)
USB_LINK_X = 21.5    # J2: USB-C link to other half (right port, seen from top)
MCU_XY = (14.0, 30.0)
BTN_RESET_XY = (6.5, 48.0)
BTN_BOOT_XY = (19.5, 48.0)

# ---- mechanical stack-up (z = 0 at PCB top surface, +z up) ----------------
PCB_T = 1.6
MOUNT_HOLE_D = 2.4          # PCB clearance hole for M2
STACK = {
    "pcb_t": PCB_T,
    "under_pcb_clear": 4.0,     # USB-C shell is 3.3 mm tall under the PCB
    "floor_t": 2.0,
    "wall_t": 2.4,
    "pcb_gap": 0.4,             # PCB edge to case wall
    "ledge_w": 1.0,             # PCB rests on this perimeter ledge
    "mx_plate_t": 5.0,          # MX: plate top is 5.0 mm above PCB top
    "mx_lip_t": 1.5,            # MX clip-in thickness
    "mx_cutout": 14.0,
    "mx_relief": 15.6,
    "choc_plate_t": 2.2,        # Choc: plate top is 2.2 mm above PCB top
    "choc_lip_t": 1.2,          # Choc clip-in thickness
    "choc_cutout": 13.8,
    "choc_relief": 14.8,
    "boss_d": 6.0,
    "insert_hole_d": 3.1,       # M2 heat-set insert pilot hole (McMaster 94180A307 wants 3.0; prints run small)
    "insert_depth": 3.6,
    "screw_clear_d": 2.4,
}


def rot(x, y, deg):
    """Rotate (x, y) clockwise-as-seen-from-top (y-down coordinates)."""
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return (x * c - y * s, x * s + y * c)


def keys_left(variant):
    """Return list of key dicts for the left half."""
    keys = []
    for r in range(VARIANTS[variant]["rows"]):
        for c in range(NCOLS):
            keys.append(dict(name="K%d%d" % (r, c), row=r, col=c,
                             x=c * U, y=r * U - STAGGER[c], rot=0.0))
    return keys


def y_top():
    """Straight top edge: above the highest column."""
    return -max(STAGGER) - H - EDGE_MARGIN


def y_bottom(variant):
    """Straight bottom edge: below the lowest column."""
    return (VARIANTS[variant]["rows"] - 1) * U - min(STAGGER) + H + EDGE_MARGIN


def x_left():
    return -H - EDGE_MARGIN


def block_origin_left():
    return (5 * U + H + BLOCK_GAP, y_top())


def x_right():
    return block_origin_left()[0] + BLOCK_W


def col_bottom(variant, c):
    """Bottom edge of column c's last key cell."""
    return (VARIANTS[variant]["rows"] - 1) * U - STAGGER[c] + H


def holes_left(variant):
    """M2 mounting holes (PCB, plate and tray bosses), left half.

    The straight top and bottom edges leave free strips above the low columns and
    below the high ones; three holes sit in those, two in the MCU strip.
    """
    bx, by = block_origin_left()
    return [
        dict(name="H1", x=0.5 * U, y=-H - 4.7),                    # top, between the two outer columns
        dict(name="H2", x=5 * U + 2.0, y=-STAGGER[5] - H - 3.7),   # top, above the inner column (by the USB ports)
        dict(name="H3", x=bx + BLOCK_W / 2, y=by + 56.0),          # below the MCU (on the block centre line, so it
                                                                    # clears the un-mirrored block on both halves)
        dict(name="H4", x=2 * U, y=col_bottom(variant, 2) + 3.45),  # bottom, under the ring-finger column
        dict(name="H5", x=bx + 22.0, y=y_bottom(variant) - 6.0),   # bottom inner corner
    ]


def mirror_key(k):
    k = dict(k)
    k["x"] = -k["x"]
    k["rot"] = -k["rot"]
    return k


def layout(variant, hand):
    """Everything (except the outline polygon) for one board."""
    ks = keys_left(variant)
    hs = holes_left(variant)
    bx, by = block_origin_left()
    rect = [x_left(), y_top(), x_right(), y_bottom(variant)]
    if hand == "right":
        ks = [mirror_key(k) for k in ks]
        hs = [dict(h, x=-h["x"]) for h in hs]
        bx = -bx - BLOCK_W      # block is NOT mirrored, only relocated
        rect = [-rect[2], rect[1], -rect[0], rect[3]]
    rows = VARIANTS[variant]["rows"]
    return dict(
        variant=variant, hand=hand, U=U,
        rows=rows, main_rows=rows, cols=NCOLS,
        keys=ks, holes=hs, rect=rect,
        block=dict(x=bx, y=by, w=BLOCK_W, h=BLOCK_H,
                   usb_host_x=bx + USB_HOST_X, usb_link_x=bx + USB_LINK_X,
                   mcu=(bx + MCU_XY[0], by + MCU_XY[1]),
                   btn_reset=(bx + BTN_RESET_XY[0], by + BTN_RESET_XY[1]),
                   btn_boot=(bx + BTN_BOOT_XY[0], by + BTN_BOOT_XY[1])),
        y_top=y_top(), stack=STACK, mount_hole_d=MOUNT_HOLE_D,
    )
