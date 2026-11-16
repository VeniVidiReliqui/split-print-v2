"""
split-print-v2 — the controller-block circuit (everything except the key
matrix) as data.  Used by generate_pcb.py (placement + nets), by make_bom.py
and by the docs.  Pure Python.

Positions are TOP-VIEW block coordinates in mm (see layout/layout.py); all SMD
parts are mounted on the BOTTOM of the board.  `face=(pad, (x, y))` picks the
footprint rotation (0/90/180/270) that puts that pad closest to that point.
"""

MCU_X, MCU_Y = 16.0, 28.0      # must match layout.MCU_XY
USB_EDGE_INSET = 2.6           # USB-C footprint origin is this far inside the board edge

# Matrix GPIO assignment.  The MCU block is not mirrored between the halves, so
# each half uses the GPIOs on the side of the chip that faces its keys:
# left half -> GPIO19..29 (chip pins 31-43), right half -> GPIO4..14 (pins 7-18).
ROW_GPIO = {"left": [25, 26, 27, 28, 29], "right": [4, 5, 6, 7, 8]}       # ROW0..ROW4 (48-key: ROW0..ROW3)
COL_GPIO = {"left": [19, 20, 21, 22, 23, 24], "right": [9, 10, 11, 12, 13, 14]}   # COL0 (outer) .. COL5 (inner)
GPIO_LINK_A = 0      # link data A  (USB-C D+)  UART0 TX / I2C0 SDA
GPIO_LINK_B = 1      # link data B  (USB-C D-)  UART0 RX / I2C0 SCL
GPIO_HAND = 2        # high = left half, low = right half
GPIO_VSENSE = 3      # host VBUS present (divided to 3.3 V)
GPIO_EXP_SDA = 16    # expansion header (I2C0 SDA)
GPIO_EXP_SCL = 17    # expansion header (I2C0 SCL)

# RP2350A QFN-60 pin -> GPIO number
_GPIO_PIN = {0: 2, 1: 3, 2: 4, 3: 5, 4: 7, 5: 8, 6: 9, 7: 10, 8: 12, 9: 13, 10: 14,
             11: 15, 12: 16, 13: 17, 14: 18, 15: 19, 16: 27, 17: 28, 18: 29, 19: 31,
             20: 32, 21: 33, 22: 34, 23: 35, 24: 36, 25: 37, 26: 40, 27: 41, 28: 42, 29: 43}

LIB = {
    "QFN60": ("Package_DFN_QFN", "QFN-60-1EP_7x7mm_P0.4mm_EP3.4x3.4mm"),
    "SOIC8": ("Package_SO", "SOIC-8_5.3x5.3mm_P1.27mm"),
    "SOT235": ("Package_TO_SOT_SMD", "SOT-23-5"),
    "SOT236": ("Package_TO_SOT_SMD", "SOT-23-6"),
    "SOD123": ("Diode_SMD", "D_SOD-123"),
    "XTAL": ("Crystal", "Crystal_SMD_3225-4Pin_3.2x2.5mm"),
    "L2016": ("Inductor_SMD", "L_Abracon_AOTA-B201610S"),
    "BTN": ("Button_Switch_SMD", "SW_Push_1P1T_XKB_TS-1187A"),
    "F1206": ("Fuse", "Fuse_1206_3216Metric"),
    "R0402": ("Resistor_SMD", "R_0402_1005Metric"),
    "C0402": ("Capacitor_SMD", "C_0402_1005Metric"),
    "C0805": ("Capacitor_SMD", "C_0805_2012Metric"),
    "TP": ("TestPoint", "TestPoint_Pad_D1.5mm"),
    "HDR4": ("Connector_PinHeader_2.54mm", "PinHeader_1x04_P2.54mm_Vertical"),
    "USBC": ("Connector_USB", "USB_C_Receptacle_HRO_TYPE-C-31-M-12"),
}

# footprint key -> KiCad schematic symbol (library, name); used by tools/gen_schematic.py
SYMBOL = {
    "QFN60": ("MCU_RaspberryPi", "RP2350A"), "SOIC8": ("Memory_Flash", "W25Q128JVS"),
    "SOT235": ("Regulator_Linear", "AP2112K-3.3"), "SOT236": ("Power_Protection", "USBLC6-2SC6"),
    "SOD123": ("Device", "D"), "XTAL": ("Device", "Crystal_GND24"), "L2016": ("Device", "L"),
    "BTN": ("Switch", "SW_Push"), "F1206": ("Device", "Polyfuse"), "R0402": ("Device", "R"),
    "C0402": ("Device", "C"), "C0805": ("Device", "C"), "TP": ("Connector", "TestPoint"),
    "HDR4": ("Connector_Generic", "Conn_01x04"), "USBC": ("Connector", "USB_C_Receptacle_USB2.0_16P"),
}

# value -> (description, manufacturer part, LCSC part number (VERIFY before ordering))
PARTS = {
    "RP2350A": ("MCU, dual Cortex-M33/RISC-V, QFN-60", "Raspberry Pi RP2350A0A2 (SC1512)", "C42411118"),
    "W25Q128JVS": ("16 MB QSPI NOR flash, SOIC-8 208 mil", "Winbond W25Q128JVSIQ", "C97521"),
    "AP2112K-3.3": ("3.3 V 600 mA LDO, SOT-23-5", "Diodes Inc. AP2112K-3.3TRG1", "C51118"),
    "USBLC6-2SC6": ("USB ESD protection, SOT-23-6", "ST USBLC6-2SC6", "C7519"),
    "1N4148W": ("Switching diode, SOD-123", "1N4148W", "C81598"),
    "B5819W": ("1 A 40 V Schottky, SOD-123", "B5819W", "C8598"),
    "12MHz": ("12 MHz crystal, 3225, 10 pF", "Abracon ABM8-272-T3", "C20625731"),
    "3.3uH": ("3.3 uH polarised inductor, 2016", "Abracon AOTA-B201610S3R3-101-T", "C42411119"),
    "TS-1187A": ("Tactile switch 5.1x5.1 mm SMD", "XKB TS-1187A-B-A-B", "C318884"),
    "500mA PTC": ("Resettable fuse 500 mA hold, 1206", "e.g. Littelfuse 1206L050YR", "C883133"),
    "USB-C 16P": ("USB-C 2.0 receptacle, 16-pin, top-mount", "Korean Hroparts TYPE-C-31-M-12", "C165948"),
    "100n": ("100 nF 16 V X7R 0402", "generic", "C1525"),
    "4.7u": ("4.7 uF 6.3 V X5R 0402", "generic", "C23733"),
    "15p": ("15 pF 50 V C0G 0402", "generic", "C1548"),
    "10u": ("10 uF 16 V X5R 0805", "generic", "C15850"),
    "27R": ("27 ohm 1% 0402", "generic", "C25100"),
    "33R": ("33 ohm 1% 0402", "generic", "C25105"),
    "220R": ("220 ohm 1% 0402", "generic", "C25091"),
    "1k": ("1 k 1% 0402", "generic", "C11702"),
    "4.7k": ("4.7 k 1% 0402", "generic", "C25900"),
    "5.1k": ("5.1 k 1% 0402", "generic", "C25905"),
    "10k": ("10 k 1% 0402", "generic", "C25744"),
}


def mcu_pin_nets(rows, hand):
    n = {str(p): "+3V3" for p in (1, 11, 20, 30, 38, 45, 44, 53, 54, 49)}
    n.update({str(p): "+1V1" for p in (6, 23, 39, 50)})
    n.update({"46": "VREG_AVDD", "47": "GND", "48": "VREG_LX", "61": "GND",
              "21": "XIN", "22": "XOUT", "24": "SWCLK", "25": "SWDIO", "26": "RUN",
              "51": "USB_DM", "52": "USB_DP", "55": "QSPI_SD3", "56": "QSPI_SCLK",
              "57": "QSPI_SD0", "58": "QSPI_SD2", "59": "QSPI_SD1", "60": "QSPI_SS"})
    g = {GPIO_LINK_A: "LINK_A", GPIO_LINK_B: "LINK_B", GPIO_HAND: "HAND",
         GPIO_VSENSE: "VSENSE", GPIO_EXP_SDA: "EXP_SDA", GPIO_EXP_SCL: "EXP_SCL"}
    for i in range(rows):
        g[ROW_GPIO[hand][i]] = "ROW%d" % i
    for i in range(6):
        g[COL_GPIO[hand][i]] = "COL%d" % i
    for gpio, net in g.items():
        n[str(_GPIO_PIN[gpio])] = net
    return n


def usb_nets(vbus, dp, dm, cc1, cc2):
    n = {p: "GND" for p in ("A1", "A12", "B1", "B12", "SH")}
    n.update({p: vbus for p in ("A4", "A9", "B4", "B9")})
    n.update({"A6": dp, "B6": dp, "A7": dm, "B7": dm})
    if cc1:
        n["A5"] = cc1
    if cc2:
        n["B5"] = cc2
    return n


def parts(rows, hand):
    """List of dicts: ref, value, fp, x, y, nets{pad: net}, face, side, flags."""
    cx, cy = MCU_X, MCU_Y
    P = []

    def add(ref, value, fp, x, y, nets, face=None, side="B", **kw):
        P.append(dict(ref=ref, value=value, fp=fp, x=x, y=y, nets=nets, face=face, side=side, **kw))

    def two(ref, value, fp, x, y, n1, n2, toward):
        """2-pad part with pad 1 pointing in direction `toward` ('N','S','E','W')."""
        d = {"N": (0, -1), "S": (0, 1), "E": (1, 0), "W": (-1, 0)}[toward]
        add(ref, value, fp, x, y, {"1": n1, "2": n2}, face=("1", (x + d[0], y + d[1])))

    # --- MCU -------------------------------------------------------------
    add("U1", "RP2350A", "QFN60", cx, cy, mcu_pin_nets(rows, hand), face=("53", (cx, cy - 5)))

    # core regulator (keep tight to pins 46-50, per the RP2350 hardware design guide)
    two("C6", "4.7u", "C0402", cx - 2.0, cy - 5.3, "+3V3", "GND", "E")         # VREG_VIN / PGND
    two("L1", "3.3uH", "L2016", cx - 5.3, cy - 6.3, "VREG_LX", "+1V1", "E")
    two("C7", "4.7u", "C0402", cx - 8.0, cy - 6.3, "+1V1", "GND", "E")         # regulator output
    two("C9", "4.7u", "C0402", cx - 5.7, cy - 3.9, "VREG_AVDD", "GND", "E")
    two("R3", "33R", "R0402", cx - 7.8, cy - 3.9, "VREG_AVDD", "+3V3", "E")
    # decoupling
    two("C10", "100n", "C0402", cx + 0.0, cy - 5.4, "+3V3", "GND", "S")        # USB_OTP_VDD / QSPI_IOVDD
    two("C11", "100n", "C0402", cx - 5.7, cy - 2.6, "+3V3", "GND", "E")        # IOVDD 45 / ADC_AVDD 44
    two("C12", "100n", "C0402", cx - 5.7, cy - 0.5, "+1V1", "GND", "E")        # DVDD 39
    two("C13", "100n", "C0402", cx - 5.7, cy + 0.7, "+3V3", "GND", "E")        # IOVDD 38
    two("C14", "100n", "C0402", cx + 6.3, cy - 3.3, "+3V3", "GND", "W")        # IOVDD 1
    two("C15", "100n", "C0402", cx + 6.3, cy - 0.8, "+1V1", "GND", "W")        # DVDD 6
    two("C16", "100n", "C0402", cx + 6.3, cy + 1.2, "+3V3", "GND", "W")        # IOVDD 11
    two("C17", "100n", "C0402", cx - 2.8, cy + 5.7, "+3V3", "GND", "N")        # IOVDD 30
    two("C18", "100n", "C0402", cx - 0.2, cy + 5.7, "+1V1", "GND", "N")        # DVDD 23
    two("C19", "100n", "C0402", cx + 1.5, cy + 6.6, "+3V3", "GND", "N")        # IOVDD 20
    # crystal
    add("Y1", "12MHz", "XTAL", cx + 0.6, cy + 10.0, {"1": "XIN", "3": "XOUT_R", "2": "GND", "4": "GND"})
    two("R2", "1k", "R0402", cx - 0.5, cy + 7.5, "XOUT", "XOUT_R", "E")
    two("C4", "15p", "C0402", cx - 2.9, cy + 10.0, "XIN", "GND", "N")          # sits beside crystal pad 1
    two("C5", "15p", "C0402", cx + 4.1, cy + 10.0, "XOUT_R", "GND", "N")        # sits beside crystal pad 3
    # run / swd
    two("R1", "10k", "R0402", cx - 4.9, cy + 6.5, "RUN", "+3V3", "N")
    add("TP1", "SWCLK", "TP", cx - 7.5, cy + 9.0, {"1": "SWCLK"}, no_bom=True)
    add("TP2", "SWDIO", "TP", cx - 7.5, cy + 11.5, {"1": "SWDIO"}, no_bom=True)
    add("TP3", "GND", "TP", cx - 7.5, cy + 14.0, {"1": "GND"}, no_bom=True)
    # usb data termination
    two("R7", "27R", "R0402", cx - 1.7, cy - 7.4, "USB_DM", "USB_D-", "S")
    two("R8", "27R", "R0402", cx - 0.6, cy - 7.4, "USB_DP", "USB_D+", "S")

    # --- flash + boot ------------------------------------------------------
    add("U2", "W25Q128JVS", "SOIC8", 24.5, 13.5,
        {"1": "QSPI_SS", "2": "QSPI_SD1", "3": "QSPI_SD2", "4": "GND",
         "5": "QSPI_SD0", "6": "QSPI_SCLK", "7": "QSPI_SD3", "8": "+3V3"}, face=("1", (20, 16)))
    two("C3", "100n", "C0402", 24.5, 9.3, "+3V3", "GND", "E")
    two("R4", "1k", "R0402", 21.5, 19.0, "QSPI_SS", "BOOT_SW", "W")
    add("SW1", "TS-1187A", "BTN", 25.5, 39.5, {"1": "RUN", "2": "GND"}, label="RESET")
    add("SW2", "TS-1187A", "BTN", 34.0, 39.5, {"1": "BOOT_SW", "2": "GND"}, label="BOOT")

    # --- host USB-C (J1) + power -------------------------------------------
    add("J1", "USB-C 16P", "USBC", 11.0, USB_EDGE_INSET,
        usb_nets("VBUS", "USB_D+", "USB_D-", "CC1", "CC2"), face=("A6", (11.0, USB_EDGE_INSET + 4)), label="USB")
    two("R5", "5.1k", "R0402", 7.0, 9.2, "CC1", "GND", "E")
    two("R6", "5.1k", "R0402", 15.0, 9.2, "CC2", "GND", "W")
    add("U4", "USBLC6-2SC6", "SOT236", 11.0, 11.2,
        {"1": "USB_D+", "6": "USB_D+", "3": "USB_D-", "4": "USB_D-", "5": "VBUS", "2": "GND"},
        face=("2", (11.0, 9.0)))
    two("F1", "500mA PTC", "F1206", 3.2, 11.5, "VBUS", "VBUS_F", "N")
    two("D1", "B5819W", "SOD123", 3.2, 17.5, "+5V", "VBUS_F", "S")             # pad 1 = cathode
    add("U3", "AP2112K-3.3", "SOT235", 3.6, 24.0,
        {"1": "+5V", "2": "GND", "3": "+5V", "5": "+3V3"}, face=("2", (3.6, 22.0)))
    two("C1", "10u", "C0805", 3.4, 28.5, "+5V", "GND", "W")
    two("C2", "10u", "C0805", 7.0, 29.6, "+3V3", "GND", "N")
    two("R10", "5.1k", "R0402", 6.8, 12.0, "VBUS", "VSENSE", "N")
    two("R11", "10k", "R0402", 6.8, 14.4, "VSENSE", "GND", "N")

    # --- link USB-C (J2) ---------------------------------------------------
    add("J2", "USB-C 16P", "USBC", 29.0, USB_EDGE_INSET,
        usb_nets("+5V", "LINK_A_CON", "LINK_B_CON", None, None), face=("A6", (29.0, USB_EDGE_INSET + 4)), label="LINK")
    add("U5", "USBLC6-2SC6", "SOT236", 32.5, 11.0,
        {"1": "LINK_A_CON", "6": "LINK_A_CON", "3": "LINK_B_CON", "4": "LINK_B_CON", "5": "+5V", "2": "GND"},
        face=("2", (32.5, 9.0)))
    two("R13", "220R", "R0402", 36.5, 10.0, "LINK_A_CON", "LINK_A", "W")
    two("R14", "220R", "R0402", 36.5, 11.2, "LINK_B_CON", "LINK_B", "W")
    two("R15", "4.7k", "R0402", 36.5, 12.6, "LINK_A", "+3V3", "W")
    two("R16", "4.7k", "R0402", 36.5, 13.8, "LINK_B", "+3V3", "W")

    # --- handedness strap, expansion header --------------------------------
    two("R12", "10k", "R0402", 27.0, 26.0, "HAND", "+3V3" if hand == "left" else "GND", "W")
    add("J3", "EXP 1x4", "HDR4", 36.5, 24.0,
        {"1": "GND", "2": "+3V3", "3": "EXP_SDA", "4": "EXP_SCL"}, face=("4", (36.5, 34.0)),
        side="F", no_bom=True, label="EXP")
    return P


NETCLASSES = {
    # name: (clearance, track width, via dia, via drill)
    "Default": (0.15, 0.15, 0.6, 0.3),
    "Rail": (0.15, 0.25, 0.6, 0.3),
    "Power": (0.15, 0.3, 0.6, 0.3),
}
NET_CLASS = {"+5V": "Power", "VBUS": "Power", "VBUS_F": "Power",
             "+3V3": "Rail", "+1V1": "Rail", "GND": "Rail", "VREG_LX": "Rail"}

# Nets that reach power-input pins only through passive parts (connector, fuse, diode,
# inductor).  The schematic puts a PWR_FLAG on each so that ERC knows they are driven.
PWR_FLAG_NETS = ["GND", "VBUS", "+5V", "+1V1", "VREG_AVDD"]
