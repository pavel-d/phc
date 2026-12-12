"""Style native KiCad plots without resampling or redrawing their routed copper."""

from pathlib import Path
from xml.etree import ElementTree as ET
from design import parts
import re
import json


def geometry(filename):
    svg = (Path("hardware") / ("PHC-" + filename + ".svg")).read_text()
    if 'viewBox="0.0000 0.0000 74.7776 48.7934"' not in svg:
        raise ValueError("Unexpected plot extents")
    return svg[svg.index("<g ") : svg.rindex("</svg>")]


def board(i, prefix):
    copper = geometry(prefix + "_Cu")
    layer = prefix + ".Cu"
    color = "#3cbb84" if i in (2, 5) else "#37ac81" if i == 4 else "#49e8a2"
    copper = copper.replace("#000000", color).replace("#FFFFFF", "#041a16")
    bottom = i == 6
    transform = "translate(74.8 0) scale(-1 1)" if bottom else "translate(0 0)"
    content = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 74.8 48.8" width="2992" height="1952"><title>L{i} {layer} copper and drills</title><g transform="{transform}">',
        '<rect width="74.8" height="48.8" rx="2.65" fill="#064135" stroke="#2c8866" stroke-width=".15"/>',
        copper,
    ]
    if i in (1, 6):
        # The dark underlay behind reference designators follows each assembly body.
        fab = geometry(prefix + "_Fab")
        for part in parts:
            if part.back != bottom:
                continue
            assert f"<desc>{part.ref}</desc>" in fab, part.ref
            w, h = part.box[:2]
            if part.angle % 180:
                w, h = h, w
            x, y = part.x - 1.6, part.y - 1.6
            fill = (
                "#061c19" if part.name not in ("Wire2", "Wire3", "Probe") else "#dba543"
            )
            content.append(
                f'<rect x="{x - w / 2}" y="{y - h / 2}" width="{w}" height="{h}" fill="{fill}" fill-opacity=".66" rx=".08"/>'
            )
        # Keep the fabrication outlines and KiCad's stroked reference text.
        fab = re.sub(r"#[0-9A-Fa-f]{6}", "#fff0bd", fab)
        fab = fab.replace(
            '<g class="stroked-text">',
            '<g class="stroked-text" stroke="#fffce2" stroke-width=".095">',
        )
        content.append(fab)
    for x in (2.65, 72.15):
        for y in (2.65, 46.15):
            content.append(
                f'<circle cx="{x}" cy="{y}" r="2.1" fill="#050e0f" stroke="#38856c" stroke-width=".06"/>'
            )
    content.append("</g></svg>")
    root = ET.fromstring("".join(content))
    for tag in root.iter():
        for prop in tag.attrib.pop("style", "").split(";"):
            if prop.strip():
                key, value = prop.split(":", 1)
                tag.set(key.strip(), value.strip())
    ET.register_namespace("", "http://www.w3.org/2000/svg")
    result = ET.tostring(root, encoding="unicode")
    (Path("site") / f"layer{i}.svg").write_text(result)


for i, prefix in enumerate(("F", "In1", "In2", "In3", "In4", "B"), 1):
    board(i, prefix)

# Orthographic KiCad render calibration, centred on the 74.8 mm board.
lookup = {p.ref: p for p in parts}
callouts = [
    ("U1", "ESP32-P4 · processor", 5, 3.25),
    ("U2", "32 MB flash", 5, 0),
    ("U4", "ESP32-C5 · Wi-Fi + BLE", -2.75, 2),
    ("U5", "Dual-band diplexer", -4, -2),
    ("U6", "LR2021 · sub-GHz", -3.5, -6.75),
    ("U7", "MIA-M10Q · GNSS", 0, -4),
    ("J1", "Wi-Fi + BLE · U.FL", 5, 0),
    ("J2", "868 MHz · U.FL", -5, 1),
    ("J3", "GNSS · U.FL", 5, -1),
    ("U11", "Accelerometer + gyro", 2.5, -4),
    ("U12", "Magnetometer", -5, 1),
    ("U13", "Haptic driver", 0, -5),
    ("U8", "I²S speaker amp", -5, 1),
    ("MK1", "MEMS microphone", -5, 1),
    ("J6", "microSD", -1, 6),
    ("J7", "USB-C", -1, 6),
    ("U9", "Battery charger", 3.5, 3.25),
    ("U10", "3.3 V regulator", -6, 3),
    ("U14", "Fuel gauge", -2.5, -3),
    ("J8", "Cell + thermistor", 4, -3),
    ("TP12", "Expansion contacts", 3, -4),
    ("J9", "Motor pads", 5, 1),
    ("J4", "Speaker pads", 3, -2),
    ("U3", "Processor regulator", 4, -5),
    ("SW1", "Volume + / up", 0, 5),
    ("SW2", "Volume − / down", 0, 5),
    ("SW3", "Power / sleep", 0, -5.25),
    ("Y1", "40 MHz · processor", 4, -3),
    ("Y2", "48 MHz · Wi-Fi", 0, -5),
    ("Y3", "32 MHz · sub-GHz", 0, 5),
    ("U15", "256 MB SPI NAND", -2, 4.4),
    ("U16", "Button + card inputs", -3.5, 2.5),
    ("J5", "Display + touch", -8, -6),
    ("SW4", "Action switch", 8, -6),
    ("D1", "RGB key backlight", 8, 5),
]


def centre(p):
    x = 1288 + (p.x - 39) * 30.18 * (-1 if p.back else 1)
    y = 884 + (p.y - 26) * 30.18
    return x, y


maps = []
for ref, label, dx, dy in callouts:
    p = lookup[ref]
    x, y = centre(p)
    maps.append(
        [
            ref,
            label,
            p.back,
            round(x),
            round(y),
            round(x + dx * 30.18),
            round(y + dy * 30.18),
        ]
    )
bodies = []
for p in parts:
    x, y = centre(p)
    w, h = p.box[:2]
    if p.angle % 180:
        w, h = h, w
    bodies.append(
        [
            p.ref,
            p.value,
            p.group,
            p.back,
            round(x),
            round(y),
            round(w * 30.18),
            round(h * 30.18),
        ]
    )
Path("site/parts.js").write_text(
    "window.phcLocations="
    + json.dumps(maps, ensure_ascii=False)
    + ";\n"
    + "window.phcBodies="
    + json.dumps(bodies, ensure_ascii=False)
    + ";\n"
)
