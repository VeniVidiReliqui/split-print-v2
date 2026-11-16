"""
split-print-v2 — shared layout geometry.

Single source of truth for key positions, the MCU block, mounting holes and
the stack-up.  Pure Python (runs under KiCad's bundled Python 3.9 as well as
the CAD environment).  `gen_layout.py` turns this into layout/generated/*.json,
which the PCB generator and the case generator both read.

Coordinate system: TOP VIEW, millimetres, x to the right, y DOWN (same as
KiCad).  Rotations are degrees CLOCKWISE as seen from the top.
The left half is defined explicitly; the right half is its mirror image
(x -> -x, rot -> -rot), except that chiral things (switch footprints, the MCU
block) are re-placed un-mirrored at the mirrored location.
"""
import math

U = 19.05            # key pitch (MX spacing; Choc switches use it too)
H = U / 2.0

# Column stagger, outer column -> inner column.  Positive = shifted up (away
# from the user).  Corne/Lily58-like.
STAGGER = [0.0, 0.0, 4.75, 7.125, 4.75, 2.375]
NCOLS = 6

VARIANTS = {
    "60": {"main_rows": 4},   # 6x4 + 6 bottom/thumb keys = 30 per half
    "48": {"main_rows": 3},   # 6x3 + 6 bottom/thumb keys = 24 per half
}
HANDS = ("left", "right")

# Bottom-row keys b0..b5 use these matrix columns (b0..b3 sit directly under
# columns 2..5; the two fanned thumb keys borrow the outer two column nets,
# which pass the MCU on their way in anyway).
BOTTOM_ROW_COLS = [2, 3, 4, 5, 1, 0]
THUMB_ROT = [15.0, 30.0]          # b4, b5

# ---- board outline parameters -------------------------------------------
EDGE_MARGIN = 2.2    # PCB edge beyond the key cell boundary
CLOSE_R = 16.0       # morphological closing radius (fills concave notches)
ROUND_R = 3.0        # convex corner radius

# ---- MCU block (top-view coordinates relative to the block's top-left) ----
BLOCK_W = 40.0
BLOCK_H = 46.0
BLOCK_GAP = 1.5      # gap between inner key column cell edge and the block
USB_HOST_X = 11.0    # J1: USB-C to the computer   (left port, seen from top)
USB_LINK_X = 29.0    # J2: USB-C link to other half (right port, seen from top)
MCU_XY = (16.0, 28.0)
BTN_RESET_XY = (25.5, 39.5)
BTN_BOOT_XY = (34.0, 39.5)
BLOCK_HOLE_XY = (20.0, 4.6)   # mounting hole between the two USB-C ports

# ---- mechanical stack-up (z = 0 at PCB top surface, +z up) ----------------
PCB_T = 1.6
MOUNT_HOLE_D = 2.4          # PCB clearance hole for M2
STACK = {
    "pcb_t": PCB_T,
    "under_pcb_clear": 4.0,     # USB-C shell is 3.3 mm tall under the PCB
    "floor_t": 2.0,
    "wall_t": 2.4,
    "pcb_gap": 0.4,             # PCB edge to case wall
    "ledge_w": 1.2,             # PCB rests on this perimeter ledge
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
    m = VARIANTS[variant]["main_rows"]
    keys = []
    for r in range(m):
        for c in range(NCOLS):
            keys.append(dict(name="K%d%d" % (r, c), row=r, col=c,
                             x=c * U, y=r * U - STAGGER[c], rot=0.0))
    # bottom row: b0..b3 continue columns 2..5
    for i, c in enumerate((2, 3, 4, 5)):
        keys.append(dict(name="K%d%d" % (m, BOTTOM_ROW_COLS[i]), row=m,
                         col=BOTTOM_ROW_COLS[i], x=c * U,
                         y=m * U - STAGGER[c], rot=0.0, thumb=i))
    # fanned thumb keys: each pivots about the previous key's bottom-right corner
    corner = (5 * U + H, m * U - STAGGER[5] + H)
    for j, ang in enumerate(THUMB_ROT):
        dx, dy = rot(H, -H, ang)
        i = 4 + j
        keys.append(dict(name="K%d%d" % (m, BOTTOM_ROW_COLS[i]), row=m,
                         col=BOTTOM_ROW_COLS[i], x=corner[0] + dx,
                         y=corner[1] + dy, rot=ang, thumb=i))
        ex, ey = rot(2 * H, 0, ang)
        corner = (corner[0] + ex, corner[1] + ey)
    return keys


def y_top():
    return -max(STAGGER) - H - EDGE_MARGIN


def block_origin_left():
    return (5 * U + H + BLOCK_GAP, y_top())


def holes_left(variant):
    """M2 mounting holes (PCB, plate and tray bosses), left half."""
    m = VARIANTS[variant]["main_rows"]
    ks = keys_left(variant)
    b5 = ks[-1]
    bx, by = block_origin_left()
    corner34 = (5 * U + H, m * U - STAGGER[5] + H)
    return [
        dict(name="H1", x=0.5 * U, y=-H - 4.7),                         # top-left
        dict(name="H2", x=bx + BLOCK_HOLE_XY[0], y=by + BLOCK_HOLE_XY[1]),  # between USB ports
        dict(name="H3", x=b5["x"] + 6.0, y=b5["y"] - 20.0),             # inner edge
        dict(name="H4", x=0.5 * U, y=m * U - H + 4.5),                  # bottom-left
        dict(name="H5", x=5 * U + H + 5.0, y=m * U - STAGGER[5] - H - 8.0),  # above thumb fan
        dict(name="H6", x=corner34[0] + 1.5, y=corner34[1] + 4.3),      # below thumb fan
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
    if hand == "right":
        ks = [mirror_key(k) for k in ks]
        hs = [dict(h, x=-h["x"]) for h in hs]
        bx = -bx - BLOCK_W      # block is NOT mirrored, only relocated
    return dict(
        variant=variant, hand=hand, U=U,
        main_rows=VARIANTS[variant]["main_rows"],
        rows=VARIANTS[variant]["main_rows"] + 1, cols=NCOLS,
        keys=ks, holes=hs,
        block=dict(x=bx, y=by, w=BLOCK_W, h=BLOCK_H,
                   usb_host_x=bx + USB_HOST_X, usb_link_x=bx + USB_LINK_X,
                   mcu=(bx + MCU_XY[0], by + MCU_XY[1]),
                   btn_reset=(bx + BTN_RESET_XY[0], by + BTN_RESET_XY[1]),
                   btn_boot=(bx + BTN_BOOT_XY[0], by + BTN_BOOT_XY[1])),
        y_top=y_top(), stack=STACK, mount_hole_d=MOUNT_HOLE_D,
    )
