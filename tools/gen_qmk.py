#!/usr/bin/env python3
"""
Generate the QMK keyboard definition (firmware/split_print_v2) from the layout
and the pin assignment in pcb/circuit.py, so the firmware always matches the PCB.

    python3 tools/gen_qmk.py
"""
import json
import os
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "layout"))
sys.path.insert(0, os.path.join(ROOT, "pcb"))
import layout as L   # noqa: E402
import circuit as C  # noqa: E402

KB = os.path.join(ROOT, "firmware", "split_print_v2")
FOLDER = {"60": "sixty", "48": "fortyeight"}
GAP_U = 2.0     # drawn gap between the halves in QMK Configurator, key units


def gp(n):
    return "GP%d" % n


def layout_entries(variant):
    """LAYOUT order: row by row; left half outer->inner, then right half inner->outer."""
    left = L.keys_left(variant)
    m = L.VARIANTS[variant]["main_rows"]
    rows = m + 1
    ymin = min(k["y"] for k in left)
    xmax = max(k["x"] for k in left)
    width = 2 * xmax / L.U + GAP_U + 1
    out = []
    for r in range(rows):
        ks = sorted((k for k in left if k["row"] == r), key=lambda k: k["x"])
        for k in ks:                                  # left half
            out.append({"matrix": [r, k["col"]], "x": round(k["x"] / L.U, 3), "y": round((k["y"] - ymin) / L.U, 3)})
        for k in reversed(ks):                        # right half (mirror image)
            out.append({"matrix": [r + rows, k["col"]], "x": round(width - 1 - k["x"] / L.U, 3),
                        "y": round((k["y"] - ymin) / L.U, 3)})
    return out


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)
    print("wrote", os.path.relpath(path, ROOT))


KEYMAP_60 = """\
// split-print v2, 60-key default keymap.  Generated once by tools/gen_qmk.py - edit freely.
#include QMK_KEYBOARD_H

enum layers { _BASE, _LOWER, _RAISE, _ADJUST };
#define LOWER MO(_LOWER)
#define RAISE MO(_RAISE)

const uint16_t PROGMEM keymaps[][MATRIX_ROWS][MATRIX_COLS] = {
    [_BASE] = LAYOUT(
        KC_ESC,  KC_1,    KC_2,    KC_3,    KC_4,    KC_5,                      KC_6,    KC_7,    KC_8,    KC_9,    KC_0,    KC_BSPC,
        KC_TAB,  KC_Q,    KC_W,    KC_E,    KC_R,    KC_T,                      KC_Y,    KC_U,    KC_I,    KC_O,    KC_P,    KC_BSLS,
        KC_LCTL, KC_A,    KC_S,    KC_D,    KC_F,    KC_G,                      KC_H,    KC_J,    KC_K,    KC_L,    KC_SCLN, KC_QUOT,
        KC_LSFT, KC_Z,    KC_X,    KC_C,    KC_V,    KC_B,                      KC_N,    KC_M,    KC_COMM, KC_DOT,  KC_SLSH, KC_RSFT,
                          KC_GRV,  KC_LGUI, KC_LALT, LOWER,   KC_SPC,  KC_ENT,  KC_DEL,  KC_BSPC, RAISE,   KC_MINS, KC_EQL,  KC_RGUI
    ),
    [_LOWER] = LAYOUT(
        KC_F1,   KC_F2,   KC_F3,   KC_F4,   KC_F5,   KC_F6,                     KC_F7,   KC_F8,   KC_F9,   KC_F10,  KC_F11,  KC_F12,
        _______, KC_EXLM, KC_AT,   KC_HASH, KC_DLR,  KC_PERC,                   KC_CIRC, KC_AMPR, KC_ASTR, KC_LPRN, KC_RPRN, KC_PIPE,
        _______, _______, _______, _______, _______, _______,                   KC_LEFT, KC_DOWN, KC_UP,   KC_RGHT, KC_LBRC, KC_RBRC,
        _______, _______, _______, _______, _______, _______,                   KC_HOME, KC_PGDN, KC_PGUP, KC_END,  KC_LCBR, KC_RCBR,
                          _______, _______, _______, _______, _______, _______, _______, _______, _______, KC_UNDS, KC_PLUS, _______
    ),
    [_RAISE] = LAYOUT(
        KC_F1,   KC_F2,   KC_F3,   KC_F4,   KC_F5,   KC_F6,                     KC_F7,   KC_F8,   KC_F9,   KC_F10,  KC_F11,  KC_F12,
        _______, KC_1,    KC_2,    KC_3,    KC_4,    KC_5,                      KC_6,    KC_7,    KC_8,    KC_9,    KC_0,    _______,
        _______, KC_MPRV, KC_MPLY, KC_MNXT, KC_VOLD, KC_VOLU,                   KC_MS_L, KC_MS_D, KC_MS_U, KC_MS_R, KC_BTN1, KC_BTN2,
        _______, _______, _______, _______, _______, KC_MUTE,                   KC_WH_L, KC_WH_D, KC_WH_U, KC_WH_R, _______, _______,
                          _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______
    ),
    [_ADJUST] = LAYOUT(
        QK_BOOT, _______, _______, _______, _______, _______,                   _______, _______, _______, _______, _______, QK_BOOT,
        _______, _______, _______, _______, _______, _______,                   _______, _______, _______, _______, _______, _______,
        _______, _______, _______, _______, _______, _______,                   _______, _______, _______, _______, _______, _______,
        _______, _______, _______, _______, _______, _______,                   _______, _______, _______, _______, _______, _______,
                          _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______
    )
};

layer_state_t layer_state_set_user(layer_state_t state) {
    return update_tri_layer_state(state, _LOWER, _RAISE, _ADJUST);
}
"""

KEYMAP_48 = """\
// split-print v2, 48-key default keymap.  Generated once by tools/gen_qmk.py - edit freely.
#include QMK_KEYBOARD_H

enum layers { _BASE, _LOWER, _RAISE, _ADJUST };
#define LOWER MO(_LOWER)
#define RAISE MO(_RAISE)

const uint16_t PROGMEM keymaps[][MATRIX_ROWS][MATRIX_COLS] = {
    [_BASE] = LAYOUT(
        KC_TAB,  KC_Q,    KC_W,    KC_E,    KC_R,    KC_T,                      KC_Y,    KC_U,    KC_I,    KC_O,    KC_P,    KC_BSPC,
        KC_LCTL, KC_A,    KC_S,    KC_D,    KC_F,    KC_G,                      KC_H,    KC_J,    KC_K,    KC_L,    KC_SCLN, KC_QUOT,
        KC_LSFT, KC_Z,    KC_X,    KC_C,    KC_V,    KC_B,                      KC_N,    KC_M,    KC_COMM, KC_DOT,  KC_SLSH, KC_RSFT,
                          KC_ESC,  KC_LGUI, KC_LALT, LOWER,   KC_SPC,  KC_ENT,  KC_DEL,  KC_BSPC, RAISE,   KC_MINS, KC_EQL,  KC_RGUI
    ),
    [_LOWER] = LAYOUT(
        KC_GRV,  KC_1,    KC_2,    KC_3,    KC_4,    KC_5,                      KC_6,    KC_7,    KC_8,    KC_9,    KC_0,    KC_BSLS,
        _______, KC_EXLM, KC_AT,   KC_HASH, KC_DLR,  KC_PERC,                   KC_LEFT, KC_DOWN, KC_UP,   KC_RGHT, KC_LBRC, KC_RBRC,
        _______, KC_CIRC, KC_AMPR, KC_ASTR, KC_LPRN, KC_RPRN,                   KC_HOME, KC_PGDN, KC_PGUP, KC_END,  KC_LCBR, KC_RCBR,
                          _______, _______, _______, _______, _______, _______, _______, _______, _______, KC_UNDS, KC_PLUS, _______
    ),
    [_RAISE] = LAYOUT(
        KC_F1,   KC_F2,   KC_F3,   KC_F4,   KC_F5,   KC_F6,                     KC_F7,   KC_F8,   KC_F9,   KC_F10,  KC_F11,  KC_F12,
        _______, KC_MPRV, KC_MPLY, KC_MNXT, KC_VOLD, KC_VOLU,                   KC_MS_L, KC_MS_D, KC_MS_U, KC_MS_R, KC_BTN1, KC_BTN2,
        _______, _______, _______, _______, _______, KC_MUTE,                   KC_WH_L, KC_WH_D, KC_WH_U, KC_WH_R, KC_PIPE, _______,
                          _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______
    ),
    [_ADJUST] = LAYOUT(
        QK_BOOT, _______, _______, _______, _______, _______,                   _______, _______, _______, _______, _______, QK_BOOT,
        _______, _______, _______, _______, _______, _______,                   _______, _______, _______, _______, _______, _______,
        _______, _______, _______, _______, _______, _______,                   _______, _______, _______, _______, _______, _______,
                          _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______
    )
};

layer_state_t layer_state_set_user(layer_state_t state) {
    return update_tri_layer_state(state, _LOWER, _RAISE, _ADJUST);
}
"""

CONFIG_H = """\
// split-print v2 - generated by tools/gen_qmk.py from pcb/circuit.py
#pragma once

/* ---- link between the halves --------------------------------------------
 * The LINK USB-C port carries +5V, GND and two data lines (the USB 2.0 D+/D-
 * wires, present in every USB-C cable):  D+ = GP%(a)d,  D- = GP%(b)d.
 * QMK cannot use I2C as a split transport on ARM/RP2 controllers, so the two
 * lines are used as a full-duplex UART driven by the RP2 PIO.  The cable is
 * wired straight through, so the master swaps TX and RX.                    */
#define SERIAL_USART_FULL_DUPLEX
#define SERIAL_USART_TX_PIN GP%(a)d
#define SERIAL_USART_RX_PIN GP%(b)d
#define SERIAL_USART_PIN_SWAP
#define SERIAL_USART_SPEED 460800

/* The half whose USB port sees host VBUS (through a divider) is the master. */
#define USB_VBUS_PIN GP%(v)d

/* Left/right is strapped on the PCB: GP%(h)d high = left half, low = right half. */
#define SPLIT_HAND_PIN GP%(h)d

/* Double-tap RESET to enter the UF2 bootloader. */
#define RP2040_BOOTLOADER_DOUBLE_TAP_RESET
#define RP2040_BOOTLOADER_DOUBLE_TAP_RESET_TIMEOUT 500U

/* Second-stage bootloader for the W25Q128JV (RP2040 builds only; the RP2350 boot ROM does not need one). */
#define RP2040_FLASH_W25Q080
"""

README = """\
# split-print v2 - QMK firmware

Generated by `tools/gen_qmk.py`; the pin assignment comes from `pcb/circuit.py`.

| | |
|---|---|
| Variants | `split_print_v2/sixty` (60 keys), `split_print_v2/fortyeight` (48 keys) |
| MCU | Raspberry Pi RP2350A, 16 MB QSPI flash, 12 MHz crystal |
| Matrix | COL2ROW, %(rows60)d x 6 per half (60-key) / %(rows48)d x 6 per half (48-key) |
| Left half pins | rows %(lrows)s - cols %(lcols)s |
| Right half pins | rows %(rrows)s - cols %(rcols)s |
| Link | full-duplex PIO UART on GP%(a)d / GP%(b)d through the LINK USB-C port |
| Handedness | GP%(h)d strapped on the PCB (high = left) |
| Master detect | GP%(v)d senses host VBUS |

## RP2350 support - read this first

At the time of writing, upstream QMK (`master` and `develop`) supports the RP2040
only.  `info.json` therefore says `"processor": "RP2040"` so that the keyboard
definition lints and compiles, **but an RP2040 image will not boot on the
RP2350** (different core and boot image format).  Until RP2350 support is merged,
build from a QMK fork/branch that adds it and change `processor` (and, if the
fork needs it, `board`) in `info.json` to whatever that fork calls the RP2350.
Everything else in this folder (matrix, split, pins) is MCU-independent.
Track https://github.com/qmk/qmk_firmware/issues/25881.

## Build / flash

    ln -s "$PWD/firmware/split_print_v2" ~/qmk_firmware/keyboards/split_print_v2
    qmk compile -kb split_print_v2/sixty -km default        # or split_print_v2/fortyeight

Hold BOOT while tapping RESET (or double-tap RESET once QMK is on the board; a
brand-new board with empty flash enters the bootloader by itself), then copy
the `.uf2` onto the drive that appears.  Flash **both** halves with the same
file - left/right is read from the PCB strap, no EEPROM handedness needed.
"""


def main():
    a, b, h, v = C.GPIO_LINK_A, C.GPIO_LINK_B, C.GPIO_HAND, C.GPIO_VSENSE
    for variant, folder in FOLDER.items():
        rows = L.VARIANTS[variant]["main_rows"] + 1
        info = {
            "keyboard_name": "split-print v2 (%s)" % variant,
            "usb": {"vid": "0x6E61", "pid": "0x60%s" % variant, "device_version": "2.0.0"},
            "matrix_pins": {"rows": [gp(n) for n in C.ROW_GPIO["left"][:rows]],
                            "cols": [gp(n) for n in C.COL_GPIO["left"]]},
            "split": {"matrix_pins": {"right": {"rows": [gp(n) for n in C.ROW_GPIO["right"][:rows]],
                                                "cols": [gp(n) for n in C.COL_GPIO["right"]]}}},
            "layouts": {"LAYOUT": {"layout": layout_entries(variant)}},
        }
        write(os.path.join(KB, folder, "info.json"), json.dumps(info, indent=4) + "\n")
        write(os.path.join(KB, folder, "rules.mk"), "# This file intentionally left blank\n")
        write(os.path.join(KB, folder, "keymaps", "default", "keymap.c"), KEYMAP_60 if variant == "60" else KEYMAP_48)
    common = {
        "manufacturer": "VeniVidiReliqui",
        "maintainer": "VeniVidiReliqui",
        "url": "https://github.com/VeniVidiReliqui/split-print",
        "processor": "RP2040",
        "bootloader": "rp2040",
        "diode_direction": "COL2ROW",
        "features": {"bootmagic": True, "extrakey": True, "mousekey": True, "nkro": True},
        "bootmagic": {"matrix": [0, 0]},
        "split": {"enabled": True},
    }
    # (serial driver, handedness pin and master detection live in rules.mk / config.h so
    #  the definition also loads on older QMK trees whose JSON schema lacks those keys)
    write(os.path.join(KB, "rules.mk"), "SERIAL_DRIVER = vendor\n")
    write(os.path.join(KB, "info.json"), json.dumps(common, indent=4) + "\n")
    write(os.path.join(KB, "config.h"), CONFIG_H % dict(a=a, b=b, v=v, h=h))
    write(os.path.join(KB, "readme.md"), README % dict(
        a=a, b=b, h=h, v=v, rows60=5, rows48=4,
        lrows=", ".join(gp(n) for n in C.ROW_GPIO["left"]), lcols=", ".join(gp(n) for n in C.COL_GPIO["left"]),
        rrows=", ".join(gp(n) for n in C.ROW_GPIO["right"]), rcols=", ".join(gp(n) for n in C.COL_GPIO["right"])))


if __name__ == "__main__":
    main()
