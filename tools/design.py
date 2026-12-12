"""PHC Rev C. Viewed from the rear, case top at increasing PCB y."""

from pathlib import Path
from dataclasses import dataclass
import os
from sexpdata import loads, dumps

K = (
    Path(os.getenv("K", "/Applications/KiCad/KiCad.app/Contents/SharedSupport"))
    / "footprints"
)
parts = []
W, H = 78, 52
corners = [(x, y) for x in (4.25, 73.75) for y in (4.25, 47.75)]
G, V = "GND", "3V3"


def fields(s, key):
    return [a for a in s if isinstance(a, list) and str(a[0]) == key]


def get(s, key):
    return next(iter(fields(s, key)), None)


def pad(
    num,
    x,
    y,
    w,
    h,
    shape="rect",
    extra="",
    layers='"F.Cu" "F.Mask" "F.Paste"',
    kind="smd",
):
    return loads(
        f'(pad "{num}" {kind} {shape} (at {x} {y})(size {w} {h})(layers {layers}) {extra})'
    )


def land(num, x, y, d=1):
    return pad(num, x, y, d, d, "circle", layers='"F.Cu" "F.Mask"')


@dataclass
class Part:
    ref: str
    value: str
    name: str
    x: float
    y: float
    angle: int
    back: bool
    pads: list
    nets: dict
    pins: dict
    box: tuple
    group: str
    model: str
    paste: str


def add(ref, value, lib, x, y, nets, box, angle=0, back=False, pads=None, pins=None):
    model = ""
    paste = ""
    if pads is None:
        path = (
            Path("tools/P4.kicad_mod")
            if lib == "P4"
            else next(K.glob(lib.replace(":", ".pretty/") + ".kicad_mod"))
        )
        data = loads(path.read_text())
        pads = fields(data, "pad")
        # The ICS-43434 defines its contact windows and acoustic ring as graphics.
        if ref == "MK1":
            apertures = [
                element
                for element in data
                if isinstance(element, list)
                and str(element[0]) in ("fp_rect", "fp_poly")
                and get(element, "layer")[1] == "F.Paste"
            ]
            if len(apertures) != 9 or back:
                raise ValueError(
                    "Expected five contact windows and four ring sectors on MK1"
                )
            paste = "\n".join(map(dumps, apertures)) + "\n"
        if get(data, "model"):
            model = dumps(get(data, "model"))
        lib = path.stem
        for p in pads:
            p[:] = [a for a in p if not (isinstance(a, list) and str(a[0]) == "uuid")]
    if isinstance(nets, str):
        nets = {str(i): n for i, n in enumerate(nets.split(), 1)}
    if pins is None:
        pins = {}
    if isinstance(pins, str):
        pins = {str(i): n for i, n in enumerate(pins.split(), 1)}
    numbers = {p[1] for p in pads if p[1]}
    assert numbers == set(nets), (ref, numbers ^ set(nets))
    assert not pins or set(pins) == numbers, (ref, set(pins) ^ numbers)
    assert not any(c.ref == ref for c in parts), ref
    if ref in (
        "U1",
        "U2",
        "U4",
        "U5",
        "U6",
        "U7",
        "U8",
        "U9",
        "U10",
        "U14",
        "U15",
        "J5",
        "D1",
    ):
        model = (
            '(model "${KIPRJMOD}/'
            + lib
            + '.step" (offset (xyz 0 0 0))(scale (xyz 1 1 1))(rotate (xyz 0 0 0)))'
        )
    parts.append(
        Part(
            ref,
            value,
            lib,
            x,
            y,
            angle,
            back,
            pads,
            nets,
            pins,
            box,
            group,
            model,
            paste,
        )
    )


def sm(ref, val, x, y, a, b=G, angle=0, size="0402", back=False):
    t = ref[0]
    kind = {"C": "Capacitor", "L": "Inductor", "R": "Resistor", "D": "LED"}[t]
    metric, box = {
        "0201": ("0603", (0.6, 0.3, 0.32)),
        "0402": ("1005", (1, 0.5, 0.5)),
        "0603": ("1608", (1.6, 0.8, 0.85)),
        "0805": ("2012", (2, 1.25, 1.25)),
    }[size]
    add(
        ref,
        val,
        f"{kind}_SMD:{'LED' if t == 'D' else t}_{size}_{metric}Metric",
        x,
        y,
        f"{a} {b}",
        box,
        angle,
        back,
    )


def cap(i, x, y, net=V, val="100n", angle=0, size="0402"):
    sm(f"C{i}", val, x, y, net, G, angle, size)


def res(i, x, y, a, b=V, val="10k", angle=0):
    sm(f"R{i}", val, x, y, a, b, angle)


def crystal(i, x, y, f, n):
    add(
        "Y" + str(i),
        str(f) + " MHz 10ppm",
        "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm",
        x,
        y,
        f"{n}P GND {n}N GND",
        (3.2, 2.5, 0.8),
    )


def test(ref, x, y, net):
    add(ref, net, "Probe", x, y, {"1": net}, (1, 1, 0.01), pads=[land(1, 0, 0)])


def coax(i, x, y, net, angle=0):
    add(
        "J" + str(i),
        "U.FL-R-SMT-1",
        "Connector_Coaxial:U.FL_Hirose*",
        x,
        y,
        net + " GND",
        (3, 3, 2.5),
        angle,
    )


def choke(i, x, y, value, a, b):
    add(
        "L" + str(i),
        value,
        "Inductor_SMD:L_Changjiang_FTC303015D",
        x,
        y,
        a + " " + b,
        (3, 3, 1.5),
    )


group = "Application processor"
io = """WAKE NAND_MOSI NAND_MISO ACTION LIGHT C5_WAKE LR_CS LR_MOSI LR_SCK LR_MISO LR_BUSY LR_RST LR_IRQ W_D0 W_D1 W_D2 W_D3 W_CLK W_CMD SCL SDA TP_INT TP_RST USB_N USB_P LCD_RST LCD_EN LCD_TE BCLK WS DIN DOUT AMP_EN - BOOT - TX RX SD0 SD1 SD2 SD3 SDCLK SDCMD PPS GNSS_TX GNSS_RX NAND_SCK PAD1 PAD2 PAD3 PAD4 PAD5 C5_EN""".split()
p4 = """GPIO1 GPIO2 GPIO3 GPIO4 GPIO5 GPIO6 GPIO7 GPIO8 VDD_LP GPIO9 GPIO10 GPIO11 GPIO12 GPIO13 GPIO14 GPIO15 GPIO16 GPIO17 GPIO18 GPIO19 VDD_IO0 GPIO20 GPIO21 GPIO22 GPIO23 VDD_HP0
FLASH_CS FLASH_Q FLASH_WP VDD_FLASHIO FLASH_HD FLASH_CK FLASH_D DSI_REXT DSI_D1P DSI_D1N DSI_CLKN DSI_CLKP DSI_D0P DSI_D0N VDD_MIPI CSI_D0N CSI_D0P CSI_CLKP CSI_CLKN CSI_D1N CSI_D1P CSI_REXT DM DP VDD_USBPHY GPIO24
GPIO25 VDD_HP1 GPIO26 GPIO27 GPIO28 GPIO29 VDD_PSRAM0 GPIO30 GPIO31 VDD_IO4 GPIO32 GPIO33 GPIO34 GPIO35 VDD_PSRAM1 GPIO36 GPIO37 GPIO38 VDDO_FLASH VDDO_PSRAM VDDO3 VDDO4 VDD_LDO VDD_HP2 VDD_DCDC FB_DCDC
EN_DCDC GPIO39 GPIO40 GPIO41 GPIO42 GPIO43 VDD_IO5 GPIO44 GPIO45 GPIO46 GPIO47 GPIO48 VDD_HP3 GPIO49 GPIO50 GPIO51 GPIO52 VDD_IO6 GPIO53 GPIO54 XTAL_N XTAL_P VDD_ANA VDD_BAT CHIP_PU GPIO0 GND""".split()


def assign(n):
    if n.startswith("GPIO"):
        return (["NAND_CS"] + io)[int(n[4:])]
    if n.startswith("VDD_HP"):
        return "HP"
    if n.startswith("VDD_PSRAM"):
        return "PSRAM"
    if n.startswith("VDD_"):
        return {"VDD_FLASHIO": "VFLASH", "VDD_MIPI": "DPHY"}.get(n, V)
    if (
        n.startswith("CSI_D")
        or n.startswith("CSI_CLK")
        or n in ("DM", "DP", "DSI_D1P", "DSI_D1N")
    ):
        return "-"
    return {
        "VDDO3": "DPHY",
        "VDDO4": "LDO4",
        "VDDO_FLASH": "VFLASH",
        "VDDO_PSRAM": "PSRAM",
        "XTAL_P": "XP",
        "XTAL_N": "XN",
    }.get(n, n)


assert len(io) == 54
add(
    "U1",
    "ESP32-P4NRW32X",
    "P4",
    32.025,
    24.025,
    " ".join(map(assign, p4)),
    (10, 10, 1.4),
    -90,
    pins=" ".join(p4),
)
add(
    "U2",
    "GD25Q256EWIG",
    "Package_SON:WSON-8-1EP_6x5mm_P1.27mm_EP3.4x4mm",
    29,
    12,
    "FLASH_CS FLASH_Q FLASH_WP GND FLASH_D FLASH_CK FLASH_HD VFLASH GND",
    (6, 5, 0.8),
    pins="CS DO WP GND DI CLK HOLD VCC EP",
)
res(1, 25, 10, "FLASH_CS", "VFLASH")
cap(1, 33.5, 10, "VFLASH")
crystal(1, 42, 20.95, 40, "X")
cap(2, 41, 23.1, "XP", "12p")
cap(3, 43, 18.1, "XN", "12p")
res(2, 39, 19, "CHIP_PU")
cap(4, 39, 18, "CHIP_PU", "1u")
for i, (x, y, rail, val) in enumerate(
    [
        (33, 16.7, V, "100n"),
        (33, 15.7, V, "10u"),
        (29, 16.7, V, "100n"),
        (26, 18, "HP", "100n"),
        (23.5, 18, "HP", "10u"),
        (26, 16.8, "VFLASH", "1u"),
        (24, 16.8, "VFLASH", "100n"),
        (25, 26, "DPHY", "10n"),
        (25, 27, "DPHY", "100n"),
        (24.7, 28, "DPHY", "1u"),
        (26, 30, V, "10n"),
        (26, 31, V, "100n"),
        (26, 32.35, V, "4u7"),
        (28.3, 30.8, "HP", "100n"),
        (30, 31, "PSRAM", "100n"),
        (30, 32, "PSRAM", "1u"),
        (31.9, 30.5, V, "100n"),
        (33.7, 31, "PSRAM", "100n"),
        (33.7, 32.3, "PSRAM", "1u"),
        (35.7, 30.95, "VFLASH", "1u"),
        (35.7, 31.95, "PSRAM", "1u"),
        (35.7, 32.95, "DPHY", "1u"),
        (37.7, 32.5, "LDO4", "1u"),
        (37.7, 31.5, V, "100n"),
        (37.7, 30.5, "HP", "100n"),
        (39, 29, V, "100n"),
        (40, 30.4, V, "10u"),
        (38.8, 26, V, "100n"),
        (38.8, 23.5, "HP", "100n"),
        (38.8, 22.4, V, "100n"),
        (39, 16.2, V, "100n"),
        (38.8, 20.35, V, "100n"),
        (39, 14.7, V, "10u"),
    ],
    5,
):
    cap(i, x, y, rail, val, 0, "0603" if val in ("10u", "4u7") else "0402")
res(3, 24, 20, "DSI_REXT", G, "4.02k 1%")
res(4, 24, 29, "CSI_REXT", G, "4.02k 1%")
res(5, 32, 33, "BOOT")
for i, n in enumerate(["BOOT", "TX", "RX", "CHIP_PU", G]):
    test(f"TP{i + 1}", 29 + 1.6 * i, 35, n)
add(
    "U3",
    "TLV62569DBVR",
    "Package_TO_SOT_SMD:SOT-23-5",
    43,
    28,
    "EN_DCDC GND SW_HP 3V3 FB_DCDC",
    (3, 3, 1.5),
    pins="EN GND SW VIN FB",
)
choke(1, 43, 32, "1uH 3A", "SW_HP", "HP")
cap(38, 46.2, 29, V, "10u", 0, "0603")
cap(39, 46.2, 32, "HP", "22u", 0, "0805")
res(6, 46, 26, "HP", "FB_DCDC", "499k 1%")
res(7, 46, 25, "FB_DCDC", G, "499k 1%")
sm("C40", "22p", 46, 27, "HP", "FB_DCDC")

group = "Dual band and BLE"
add(
    "U4",
    "ESP32-C5HF4",
    "Package_DFN_QFN:QFN-48-1EP_6x6mm_P0.4mm_EP4.6x4.6mm",
    14,
    13,
    """3V3 GND 3V3 WXN WXT 3V3 C5_EN 3V3 - - - - - - C5_WAKE W_D1 W_D0 W_CLK W_CMD C5_TX C5_RX W_D3 W_D2 3V3 - - - - - - - - - - - - - C5_BOOT 3V3 RF_VDD RF_VDD WIFI2 GND 3V3 3V3 3V3 GND WIFI5 GND""",
    (6, 6, 1),
    0,
    pins="""VDDA6 GND VDDA7 XTAL_N XTAL_P VDDA8 CHIP_PU VDDPST1 GPIO0 GPIO1 GPIO2 GPIO3 GPIO4 GPIO5 GPIO6 GPIO7 GPIO8 GPIO9 GPIO10 TX RX GPIO13 GPIO14 VDDPST2 CS1 NC NC NC NC NC NC NC GPIO23 GPIO24 GPIO25 GPIO26 GPIO27 GPIO28 VDDPST3 VDDA1 VDDA2 ANT_2G GND VDDA3 VDDA4 VDDA5 GND ANT_5G GND""",
)
crystal(2, 6.65, 12.3, 48, "WX")
sm("L2", "24nH", 9.65, 13.25, "WXP", "WXT")
cap(41, 6, 15.2, "WXP", "10p")
cap(42, 6, 10.1, "WXN", "10p")
for i, (x, y, v) in enumerate(
    [
        (9, 9.5, "1u"),
        (9.5, 11, "1u"),
        (9, 15, "1u"),
        (17, 18, "100n"),
        (19, 14, "1u"),
        (19, 15, "100n"),
        (10, 8, "800f"),
        (9.5, 7, "300f"),
        (9, 5.8, "10u"),
        (19, 8, "1u"),
        (16.8, 7, "10n"),
        (19.5, 5, "100n"),
        (19, 9, "100n"),
        (21, 6.8, "10u"),
    ],
    43,
):
    cap(i, x, y, V, v, 0, "0603" if v == "10u" else "0402")
sm("L3", "2nH 500mA", 18.8, 11, "RF_VDD", V)
cap(57, 18.8, 10, "RF_VDD", "2.6p")
cap(58, 19, 12, V, "3p")
res(8, 9, 16, "C5_EN")
cap(59, 9, 17, "C5_EN", "1u")
for i, n in enumerate(["W_D3", "W_D2", "W_D1", "W_D0", "W_CMD", "W_CLK"]):
    res(9 + i, 21, 11 + i, n)
for i, n in enumerate(["C5_TX", "C5_RX", "C5_EN"]):
    test("TP" + str(6 + i), 12 + 1.6 * i, 19, n)

test("TP9", 19, 17, "C5_BOOT")
res(15, 21, 9, "C5_BOOT")
# CLC launches. The diplexer orientation places both bands on the south side.
for band, x, net, out, c, l in [
    (5, 11.8, "WIFI5", "HI", "0.5p", "1nH"),
    (2, 14.2, "WIFI2", "LO", "1.5p", "2.4nH"),
]:
    cap(
        60 + band,
        x + (-0.48 if band == 5 else 0.48),
        9,
        net,
        c,
        180 if band == 5 else 0,
        "0402",
    )
    sm("L" + str(4 if band == 5 else 5), l, x, 8, net, out, 90, "0201")
    cap(
        61 + band,
        x + (-0.48 if band == 5 else 0.48),
        7,
        out,
        c,
        180 if band == 5 else 0,
        "0402",
    )
add(
    "U5",
    "LFD182G45DCHD481",
    "LFD18",
    13,
    5.7,
    "HI GND LO - GND WLAN GND -",
    (0.8, 1.6, 0.65),
    90,
    pads=[
        pad(i + 1, x, y, w, h)
        for i, (x, y, w, h) in enumerate(
            [
                (-0.5, -0.5, 0.48, 0.25),
                (-0.5, 0, 0.48, 0.22),
                (-0.5, 0.5, 0.48, 0.25),
                (0, 0.8, 0.24, 0.4),
                (0.5, 0.5, 0.48, 0.25),
                (0.5, 0, 0.48, 0.22),
                (0.5, -0.5, 0.48, 0.25),
                (0, -0.8, 0.24, 0.4),
            ]
        )
    ],
    pins="HF GND LF NC GND ANT GND NC",
)
coax(1, 17, 3.85, "WLAN")

group = "868 MHz transceiver"
add(
    "U6",
    "LR2021",
    "Package_DFN_QFN:QFN-32-1EP_5x5mm_P0.5mm_EP3.6x3.6mm",
    14,
    37,
    """VPA VPAX - LXP LXN - - - - - - VDCC VPAX LX_B GND LX_A 3V3 LR_IRQ - LR_RST LR_MISO LR_MOSI LR_SCK LR_CS LR_BUSY VDCC TXLF TXLF RXLF GND - - GND""",
    (5, 5, 1),
    pins="""VR_PA VPAX2 NTC XTA XTB VTCXO DIO11 DIO10 DIO9 DIO8 DIO7 VDCC1 VPAX1 LXB GND_DCC LXA VBAT DIO6 DIO5 NRESET MISO MOSI SCK NSS BUSY VDCC2 RFO_LF2 RFO_LF1 RFI_LF GND RFI_HF RFO_HF GND""",
)
crystal(3, 8.5, 37, 32, "LX")
cap(67, 10, 34, "VPA", "1n")
cap(68, 10, 33, "VPAX", "2u2")
cap(69, 11, 41, "VDCC", "1u")
cap(70, 11, 42, "VPAX", "2u2")
cap(71, 17.8, 33.8, "VDCC", "1u")
cap(72, 18.1, 38.5, V, "10p")
cap(73, 18.1, 39.5)
cap(74, 18.1, 40.85, V, "4u7", 0, "0603")
sm("L6", "2.2uH", 14.8, 41.3, "LX_B", "LX_A", 0, "0805")
res(16, 18.5, 36, "LR_CS")
res(17, 18.5, 37, "LR_RST")
# E769V02A sheet 1 LF path, seeded with the corresponding E788V01A values.
match = {
    "L11": "12nH",
    "L12": "4.7nH",
    "L13": "3.9nH",
    "L14": "24nH",
    "L15": "2.4nH",
    "L24": "22nH",
    "C81": "47p",
    "C82": "22p",
    "C83": "7.5p",
    "C84": "1.8p",
    "C87": "2.2p",
    "C88": "18p",
    "C89": "3.9p",
    "C90": "1.8p",
    "C95": "DNP tune",
}
for ref, x, y, a, b, ang in [
    ("L11", 15.8, 33, "TXLF", "VPA", 0),
    ("C81", 17.6, 32.6, "VPA", G, 0),
    ("L12", 14.5, 32.2, "TXLF", "LF2", 90),
    ("C82", 14.5, 30.3, "LF2", "LF3", 90),
    ("C83", 16, 29.7, "LF3", G, 0),
    ("L13", 14.5, 28.5, "LF3", "LF4", 90),
    ("C84", 15.5, 28.5, "LF3", "LF4", 90),
    ("C89", 16, 27.3, "LF4", G, 0),
    ("L15", 14.5, 26.7, "LF4", "ANT868", 90),
    ("C90", 16, 26, "ANT868", G, 0),
    ("L14", 13, 32.5, "RXLF", "LF_RX", 90),
    ("C87", 11.6, 32, "LF_RX", G, 180),
    ("C88", 13, 27, "LF_RX", "ANT868", 90),
    ("L24", 16, 25, "ANT868", G, 0),
    ("C95", 16, 24, "ANT868", G, 0),
]:
    sm(ref, match[ref], x, y, a, b, ang)
coax(2, 15.5, 21.25, "ANT868", 90)

group = "Navigation"
gnss = {}
labels = {}
for j, row in enumerate(
    [
        "GGG-O-PGG",
        "VG.....GR",
        "-.G----.G",
        "-T......-",
        "-TGG..-.G",
        "G.GG..-.G",
        "X.GGGGG.-",
        "Y......G-",
        "---V---GG",
    ]
):
    for i, k in enumerate(row):
        if k == ".":
            continue
        n = "ABCDEFGHJ"[j] + str(i + 1)
        gnss[n] = {
            "G": G,
            "V": V,
            "O": G,
            "P": "PPS",
            "T": "MIA_LINK",
            "R": "GNSS_RF",
            "X": "GNSS_TX",
            "Y": "GNSS_RX",
            "-": "-",
        }[k]
        labels[n] = {
            "B1": "VCC",
            "J4": "V_IO",
            "A7": "TIMEPULSE",
            "G1": "TX",
            "H1": "RX",
            "B9": "RF_IN",
            "A5": "RTC_O",
            "F9": "RSVD",
            "G7": "RSVD",
            "J5": "V_BCKP",
            "J6": "VIO_SEL",
            "D1": "SDA",
            "E1": "SCL",
            "C6": "VCC_RF",
            "A4": "RTC_I",
            "H9": "LNA_EN",
            "C4": "RESET_N",
            "C7": "SAFEBOOT_N",
            "F7": "PIO6",
            "A6": "EXTINT",
        }.get(n, "GND" if k == "G" else "RSVD")
add(
    "U7",
    "MIA-M10Q-01B-01",
    "MIA",
    52,
    7,
    gnss,
    (4.5, 4.5, 1),
    pads=[
        pad(
            n,
            (int(n[1]) - 5) * 0.5,
            ("ABCDEFGHJ".index(n[0]) - 4) * 0.5,
            0.27,
            0.27,
            "circle",
            "(solder_mask_margin 0.05)",
        )
        for n in gnss
    ],
    pins=labels,
)
coax(3, 57.5, 5.5, "GNSS_RF")
cap(96, 48.3, 5.5, V, "1u")
cap(97, 48.3, 6.6)
cap(98, 51.5, 10.4)
cap(99, 53.5, 10.4, V, "1u")
group = "Audio"
add(
    "U8",
    "MAX98357AETE+T",
    "Package_DFN_QFN:TQFN-16-1EP_3x3mm_P0.5mm_EP1.23x1.23mm",
    39,
    40,
    "DOUT - GND AMP_EN - - 3V3 3V3 SPK_P SPK_N GND - - WS GND BCLK GND",
    (3, 3, 0.8),
    pins="DIN GAIN GND SD_MODE NC NC VDD VDD OUTP OUTN GND NC NC LRCLK GND BCLK EP",
)
cap(100, 40, 42.6)
cap(101, 40, 44, V, "10u", 0, "0603")
res(18, 36, 42, "AMP_EN", G, "100k")
add(
    "J4",
    "8 ohm BTL",
    "Wire2",
    43,
    40,
    "SPK_P SPK_N",
    (1.5, 4, 0.3),
    pads=[land(1, 0, 1, 1.4), land(2, 0, -1, 1.4)],
)
add(
    "MK1",
    "ICS-43434",
    "Sensor_Audio:InvenSense_ICS-43434*",
    69,
    45,
    "WS GND GND BCLK 3V3 DIN",
    (2.65, 3.5, 1),
    pins="WS LR GND SCK VDD SD",
)
cap(102, 69, 42.4)
group = "Front and side controls"
for i, (x, y, n, ang) in enumerate(
    [
        (3.25, 36, "UP", 90),
        (3.25, 16, "DOWN", 90),
        (28, 48.75, "WAKE", 180),
        (72.5, 26, "ACTION", 0),
    ],
    1,
):
    add(
        f"SW{i}",
        "B3U-1000P" if i == 4 else "B3U-3000P",
        "Button_Switch_SMD:SW_SPST_B3U-" + ("1000P" if i == 4 else "3000P"),
        x,
        y,
        n + " GND",
        (3, 2.5, 1.65),
        ang,
        i == 4,
    )
    res(
        18 + i,
        6.8 if i < 3 else (28 if i == 3 else 68),
        y + (-3 if i == 1 else 2 if i == 2 else -3.2 if i == 3 else 0),
        n,
    )
# Worldsemi V6 runs from 3.3 V and incorporates the drive circuitry.
# KiCad's footprint is rotated 180 degrees from the datasheet top view.
add(
    "D1",
    "WS2812B-2020-V6",
    "LED_SMD:LED_WS2812B-2020_PLCC4_2.0x2.0mm",
    72.5,
    29.15,
    "- GND LED_DATA 3V3",
    (2, 2, 0.84),
    180,
    True,
    pins="DOUT GND DIN VDD",
)
res(23, 68, 28, "LIGHT", "LED_DATA", "470")
for i, n in enumerate(["PAD1", "PAD2", "PAD3", "PAD4", "PAD5", G, V]):
    test(f"TP{10 + i}", 36 + 2 * i, 48, n)
group = "Touch and DSI"
add(
    "J5",
    "AXE530127",
    "A4S_30",
    4.95,
    26,
    "GND - SCL GND SDA 3V3 TP_INT - TP_RST - 3V3 GND - - GND GND GND DSI_CLKP LCD_RST DSI_CLKN LCD_EN GND 3V3 DSI_D0P 3V3 DSI_D0N LCD_TE GND 3V3 3V3",
    (2.5, 8.5, 0.8),
    0,
    True,
    pads=[
        pad(i + 1, -1.1 if i % 2 == 0 else 1.1, (7 - i // 2) * 0.4, 0.7, 0.2)
        for i in range(30)
    ]
    + [pad("", x, y, 0.65, 0.55) for x in [-0.9, 0.9] for y in [-3.85, 3.85]],
    pins="GND NC SCL SCK SDA CS INT SDI3 TRST SDI2 TP_VCC DCX NC SDIO IM1 GND IM0 CLKP RESET CLKN PWR_EN GND VCI D0P VDDIO D0N TE GND VBAT VBAT",
)
# Share R33/R34 stock. Bring up this six-device bus at 100 kHz.
res(24, 8, 23, "SCL", V, "5.1k")
res(25, 8, 24, "SDA", V, "5.1k")
cap(103, 8, 28)
cap(104, 8, 29.3, V, "10u", 0, "0603")
res(26, 8, 26, "LCD_EN", G, "100k")

group = "Storage and USB"
add(
    "J6",
    "DM3D-SF",
    "Connector_Card:microSD_HC_Hirose_DM3D-SF",
    69.5,
    14,
    dict(
        zip(
            "1 2 3 4 5 6 7 8 9 10 SH".split(),
            "SD2 SD3 SDCMD 3V3 SDCLK GND SD0 SD1 CARD_DET GND GND".split(),
        )
    ),
    (12.75, 11.45, 1.7),
    -90,
)
for i, n in enumerate(["SD1", "SD0", "SDCMD", "SD3", "SD2", "CARD_DET"]):
    res(27 + i, 61.5, 10 + i * 1.5, n)
cap(105, 61.5, 19)
cap(106, 61.5, 20.4, V, "10u", 0, "0603")
usb = {
    s + str(i): n
    for s in "AB"
    for i, n in zip(
        [1, 4, 5, 6, 7, 8, 9, 12],
        [G, "VBUS", "CC" + s, "UPLUS", "UMINUS", "-", "VBUS", G],
    )
}
usb["SH"] = G
add(
    "J7",
    "USB4105-GF-A",
    "Connector_USB:USB_C_Receptacle_GCT_USB4105*",
    73.1,
    35,
    usb,
    (9, 7.35, 3.3),
    90,
)
res(33, 67, 32, "CCA", G, "5.1k")
res(34, 67, 38, "CCB", G, "5.1k")
res(35, 37, 34, "USB_N", "UMINUS", "22")
res(36, 37, 35, "USB_P", "UPLUS", "22")
for i, n in enumerate(["UPLUS", "UMINUS", "CCA", "CCB"]):
    add(
        f"D{i + 2}",
        "PESD5V0S1UL",
        "Diode_SMD:D_SOD-882",
        65,
        33.5 + i * 1.1,
        n + " GND",
        (1, 0.6, 0.5),
    )
group = "Power path"
add(
    "U9",
    "BQ24074RGTR",
    "Package_DFN_QFN:VQFN-16-1EP_3x3mm_P0.5mm_EP1.68x1.68mm",
    59,
    35,
    "NTC BAT BAT GND GND SYS - GND CHG SYS SYS ILIM VBUS - - ISET GND",
    (3, 3, 1),
    pins="TS BAT BAT CE EN2 EN1 PGOOD VSS CHG OUT OUT ILIM IN TMR ITERM ISET EP",
)
res(37, 57.5, 32.2, "ISET", G, "3.57k 1%")
res(38, 62, 34, "ILIM", G, "3.24k 1%")
test("TP17", 62, 36, "CHG")
cap(107, 60, 32, "VBUS", "1u")
cap(108, 56, 35, "BAT", "4u7", 90, "0603")
cap(109, 60, 38, "SYS", "10u", 0, "0603")
add(
    "J8",
    "Protected 1S + NTC",
    "Wire3",
    55,
    30,
    "BAT NTC GND",
    (6, 1.6, 0.3),
    pads=[land(i + 1, 2 * (i - 1), 0, 1.5) for i in range(3)],
)
add(
    "U10",
    "TPS63021DSJR",
    "DSJ14",
    54,
    41,
    "SYS GND 3V3 3V3 3V3 L_OUT L_OUT L_IN L_IN SYS SYS SYS GND - GND",
    (3, 4, 1),
    pads=[
        pad(
            i + 1,
            -1.43 if i < 7 else 1.43,
            (i - 3 if i < 7 else 10 - i) * 0.5,
            0.75,
            0.26,
        )
        for i in range(14)
    ]
    + [pad(15, 0, 0, 1.6, 3.4, extra="(solder_paste_margin -0.14)")],
    pins="VINA GND FB VOUT VOUT L2 L2 L1 L1 VIN VIN EN PS_SYNC PG EP",
)
choke(7, 54, 45, "1.5uH 4A", "L_OUT", "L_IN")
cap(110, 53, 38, "SYS", "100n")
for i in range(2):
    cap(111 + i, 57.4, 40 + 1.5 * i, "SYS", "10u", 0, "0603")
for i in range(3):
    cap(113 + i, 50.5, 39 + 1.8 * i, V, "22u", 180, "0805")

# Shared 3V3 I2C bus. Poll motion and field readings, leave INT1 low/floating at POR.
group = "Motion and field sensing"
add(
    "U11",
    "LSM6DSOTR",
    "Package_LGA:LGA-14_3x2.5mm_P0.5mm_LayoutBorder3x4y",
    43,
    12,
    "GND GND GND - 3V3 GND GND 3V3 - - - 3V3 SCL SDA",
    (3, 2.5, 0.86),
    pins="SA0 SDX SCX INT1 VDDIO GND GND VDD INT2 OCS_AUX SDO_AUX CS SCL SDA",
)
cap(116, 42.4, 14)
cap(117, 45.5, 12.7, V, "100n", 90)
add(
    "U12",
    "LIS2MDLTR",
    "Package_LGA:LGA-12_2x2mm_P0.5mm",
    21.5,
    44,
    "SCL - 3V3 SDA MAG_CAP GND - GND 3V3 3V3 - -",
    (2, 2, 0.7),
    pins="SCL NC CS SDA C1 GND DRDY GND VDD VDDIO NC NC",
)
cap(118, 21.35, 45.9, "MAG_CAP", "220n")
cap(119, 23.5, 44, V, "100n", 90)
cap(120, 21.65, 42.1)
cap(121, 22.5, 40.9, V, "10u", 0, "0603")
group = "Haptic feedback"
# DGS pinout, I2C software trigger, hold EN high, use software standby.
add(
    "U13",
    "DRV2605LDGSR",
    "Package_SO:TSSOP-10_3x3mm_P0.5mm",
    54,
    22,
    "HREG SCL SDA GND 3V3 3V3 HAPTIC_P GND HAPTIC_N 3V3",
    (5, 3, 1.1),
    pins="REG SCL SDA TRIG EN VDD_NC OUTP GND OUTN VDD",
)
cap(122, 51.6, 19.7, "HREG", "1u")
cap(123, 56.5, 19.7, V, "1u")
add(
    "J9",
    "C08-005 LRA",
    "Wire2",
    59,
    22,
    "HAPTIC_P HAPTIC_N",
    (1.5, 4, 0.3),
    pads=[land(1, 0, 1, 1.4), land(2, 0, -1, 1.4)],
)
group = "Cell monitoring"
add(
    "U14",
    "MAX17048G+T10",
    "Package_DFN_QFN:TDFN-8-1EP_2x2mm_P0.5mm_EP0.8x1.2mm",
    51,
    33,
    "GND BAT BAT GND - GND SCL SDA GND",
    (2, 2, 0.8),
    pins="CTG CELL VDD GND ALRT QSTRT SCL SDA EP",
    angle=180,
)
cap(124, 53, 32.7, "BAT", "100n", 90)

# Dedicated single-bit SPI3 bus. Keep /HOLD and /WP inactive together.
group = "Internal storage"
add(
    "U15",
    "W25N02KVZEIR",
    "Package_SON:WSON-8-1EP_8x6mm_P1.27mm_EP3.4x4.3mm",
    39,
    6.25,
    "NAND_CS NAND_MISO NAND_CTRL GND NAND_MOSI NAND_SCK NAND_CTRL 3V3 GND",
    (8, 6, 0.8),
    pins="CS DO WP GND DI CLK HOLD VCC EP",
)
res(39, 33.5, 4.4, "NAND_CS", angle=90)
res(40, 44.5, 6.1, "NAND_CTRL", angle=90)
cap(125, 44.5, 4.2, V, angle=90)

group = "Button and card inputs"
add(
    "U16",
    "TCA9536DGKR",
    "Package_SO:VSSOP-8_3x3mm_P0.65mm",
    26.6,
    5.8,
    "UP DOWN CARD_DET GND - SCL SDA 3V3",
    (5, 3, 1.1),
    pins="P0 P1 P2 GND P3 SCL SDA VCC",
)
cap(126, 30.6, 4.8, V, angle=90)
