"""Net-labelled KiCad schematic. Draw symbols on 50 mil grid."""

from board import parts, partname, base, save, uid, root
import re


def style(size=1, justify=""):
    return f"(effects (font (size {size} {size})) {justify})"


def prop(k, v, x, y, hide=False):
    return f'(property "{k}" "{v}" (at {x} {y} 0) {style(1.05, "(hide yes)" if hide else "")})'


def pin_type(p, i):
    # The protected pack supplies BAT and the common return at J8.
    if p.ref == "U16":
        return {
            "VCC": "power_in",
            "GND": "passive",
            "SDA": "bidirectional",
            "SCL": "input",
        }.get(p.pins[i], "bidirectional")
    if p.ref == "U15":
        return {
            "CS": "input",
            "DI": "input",
            "DO": "tri_state",
            "WP": "input",
            "HOLD": "input",
            "CLK": "input",
            "VCC": "power_in",
            "GND": "passive",
            "EP": "passive",
        }[p.pins[i]]
    if p.ref == "D1":
        return {"1": "output", "2": "power_in", "3": "input", "4": "power_in"}[i]
    if p.ref == "J8" and i in ("1", "3"):
        return "power_out"
    if p.ref not in (
        "U1",
        "U2",
        "U3",
        "U4",
        "U6",
        "U7",
        "U8",
        "U9",
        "U10",
        "U11",
        "U12",
        "U13",
        "U14",
        "MK1",
    ):
        return "passive"
    n = p.pins[i]
    # Semtech LR2021 section 3.7.2 releases MISO while NSS is high.
    if p.ref == "U6" and n == "MISO":
        return "tri_state"
    if n in ("GND", "VSS", "EP", "GND_DCC", "PGND"):
        return "passive"
    if n in (
        "VDDO_FLASH",
        "VDDO_PSRAM",
        "VDDO3",
        "VDDO4",
        "VR_PA",
        "OUT",
        "VOUT",
        "VCC_RF",
        "VDCC1",
        "VPAX1",
    ):
        return "power_out" if i not in ("5", "11") else "passive"
    if n.startswith(("VDDA", "VDDPST", "VDD_")) or n in (
        "VBAT",
        "VCC",
        "VDD",
        "VDDIO",
        "V_IO",
        "VIN",
        "VINA",
        "IN",
    ):
        return "power_in"
    if n in (
        "TIMEPULSE",
        "TX",
        "BUSY",
        "SD",
        "OUTP",
        "OUTN",
        "EN_DCDC",
        "DSI_D0P",
        "DSI_D0N",
        "DSI_CLKN",
        "DSI_CLKP",
    ):
        return "output"
    if n in (
        "RX",
        "SCK",
        "NSS",
        "MOSI",
        "EN",
        "FB",
        "LRCLK",
        "DIN",
        "BCLK",
        "CHIP_PU",
        "NRESET",
        "WS",
        "LR",
        "SD_MODE",
    ):
        return "input"
    if n in ("SCL", "TRIG", "CS", "SA0"):
        return "input"
    if n == "ALRT":
        return "open_collector"
    if n in ("DRDY", "INT1", "INT2", "REG"):
        return "output"
    if n == "SDA":
        return "bidirectional"
    if n.startswith("GPIO") or n.startswith("DIO"):
        return "bidirectional"
    return "passive"


lib = []
objects = []


def text(s, x, y, size=1.6):
    objects.append(
        f'(text "{s}" (exclude_from_sim no)(at {x} {y} 0){style(size, "(justify left bottom)")})'
    )


text(
    "PHC    /    01      POCKET HACKER COMMUNICATOR      •      REVISION C", 20, 20, 3.3
)
text(
    "Bare IC design     /     3V3 logic     /     Grouped by function     /     RF values require tuning     /     Engineering prototype",
    20,
    27,
)
x = 60
y = 40
prev = ""
for p in parts:
    count = (len(p.nets) + 1) // 2
    large = len(p.nets) > 2
    half = 13 if large else 4
    height = count * 2 + (10 if large else 8)
    if y + height + 10 > 430:
        x += 78
        y = 40
        prev = ""
    if prev != p.group:
        text(p.group.upper(), (x - 34) * 1.27, y * 1.27, 1.9)
        y += 8
        prev = p.group
    y += 4
    ref = p.ref
    name = "PHC:" + ref
    unit = ref + "_1_1"
    prefix = re.sub("[0-9]+$", "", ref)

    def props(x, y, src):
        return (
            prop("Reference", prefix if src else ref, x, y - 3.81)
            + prop("Value", p.value, x, y - 1.91)
            + prop("Footprint", partname(p), x, y, True)
        )

    sym = [
        f'(symbol "{name}" (pin_names (offset 0.65)) (exclude_from_sim no) (in_bom yes)(on_board yes) {props(0, 0, True)} (symbol "{unit}"'
    ]
    if large or prefix not in ("R", "C", "L", "SW"):
        sym.append(
            f"(rectangle(start {-half * 1.27} 1.27)(end {half * 1.27} {-(2 * count - 1) * 1.27})(stroke(width 0.254)(type default))(fill(type background)))"
        )
    else:

        def line(*pts):
            points = " ".join(f"(xy {a} {b})" for a, b in pts)
            sym.append(
                f"(polyline (pts {points})(stroke(width 0.25)(type default))(fill(type none)))"
            )

        end = {"C": 0.5, "SW": 2, "R": 2.54, "L": 2.54}[prefix]
        line((-5.08, 0), (-end, 0))
        line((end, 0), (5.08, 0))
        if prefix == "C":
            for a in (-0.5, 0.5):
                line((a, -1.65), (a, 1.65))
        if prefix == "R":
            line((-end, 0), (-end, 1), (end, 1), (end, -1), (-end, -1), (-end, 0))
        if prefix == "SW":
            line((-2, 0), (1.6, 1.3))
        if prefix == "L":
            for i in range(4):
                a = -2.54 + i * 1.27
                sym.append(
                    f"(arc(start {a} 0)(mid {a + 0.635} .635)(end {a + 1.27} 0)(stroke(width 0.25)(type default))(fill(type none)))"
                )
    posx, posy = round(x * 1.27, 4), round(y * 1.27, 4)
    inst = [
        f'(symbol (lib_id "{name}")(at {posx} {posy} 0)(unit 1)(exclude_from_sim no)(in_bom yes)(on_board yes)(dnp {"yes" if ref == "C95" else "no"})(uuid "{uid(ref)}"){props(posx, posy, False)}'
    ]
    for j, (i, n) in enumerate(p.nets.items()):
        left = j < count
        dx = (-1 if left else 1) * (half + 2)
        dy = (j % count) * 2
        px = round((x + dx) * 1.27, 5)
        py = round((y + dy) * 1.27, 5)
        label = p.pins.get(i, "~")
        sym.append(
            f'(pin {pin_type(p, i)} line (at {dx * 1.27} {-dy * 1.27} {0 if left else 180})(length 2.54)(name "{label}" {style(0.9)})(number "{i}" {style(0.74)}))'
        )
        inst.append(f'(pin "{i}" (uuid "{uid(ref + "-" + i)}"))')
        if n == "-":
            objects.append(f'(no_connect(at {px} {py})(uuid "{uid(ref + "nc" + i)}"))')
        else:
            orient = "(justify right bottom)" if left else "(justify left bottom)"
            objects.append(
                f'(global_label "{n}" (shape bidirectional) (at {px} {py} {180 if left else 0}){style(0.95, orient)}(uuid "{uid(ref + "net" + i)}"))'
            )
    sym.append("))")
    lib.append("\n".join(sym))
    inst.append(
        f'(instances (project "PHC" (path "/{root}"(reference "{ref}")(unit 1)))))'
    )
    objects.extend(inst)
    y += height - 4
assert x < 640, x
# ERC flags identify the external source or the far side of a series power inductor.
lib.append(
    '(symbol "PHC:Source" (power)(pin_names(offset 0))(exclude_from_sim no)(in_bom no)(on_board no) (property "Reference" "#FLG" (at 0 3.81 0)(effects(font(size 1 1))(hide yes)))(property "Value" "Source" (at 0 2.54 0)(effects(font(size 1 1))))(symbol "Source_1_1"(pin power_out line(at 0 0 90)(length 0)(name "~" (effects(font(size 1 1))))(number "1" (effects(font(size 1 1)))))))'
)
for i, (net, source) in enumerate(
    [("VBUS", "USB-C input"), ("HP", "L1 output"), ("RF_VDD", "L3 output")], 1
):
    x = round(1.27 * (30 + 60 * i), 3)
    y = 558.8
    text(source, x + 5, y + 1)
    objects.append(
        f'(global_label "{net}" (shape input)(at {x} {y} 180){style(1, "(justify right bottom)")})'
    )
    objects.append(
        f'(symbol(lib_id "PHC:Source")(at {x} {y} 0)(unit 1)(exclude_from_sim no)(in_bom no)(on_board no)(uuid "{uid(source)}"){prop("Reference", "#FLG0" + str(i), x, y, True)}{prop("Value", net, x, y, True)}(pin "1"(uuid "{uid(source + "1")}"))(instances(project "PHC"(path "/{root}"(reference "#FLG0{i}")(unit 1)))))'
    )
save(
    "kicad_sym",
    '(kicad_symbol_lib (version 20241209)(generator "kicad_symbol_editor")\n'
    + "\n".join(a.replace('"PHC:', '"', 1) for a in lib)
    + ")",
)
(base / "sym-lib-table").write_text(
    '(sym_lib_table\n (version 7)\n (lib (name "PHC") (type "KiCad") (uri "${KIPRJMOD}/PHC.kicad_sym") (options "") (descr "PHC"))\n)'
)
save(
    "kicad_sch",
    f'(kicad_sch (version 20250114)(generator "eeschema")(uuid "{root}")(paper "A1")(title_block(title "Pocket Hacker Communicator")(rev "C"))(lib_symbols\n'
    + "\n".join(lib)
    + ")\n"
    + "\n".join(objects)
    + '\n(sheet_instances (path "/" (page "1"))))',
)
