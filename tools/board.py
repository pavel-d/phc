import math, json, csv, sys, subprocess, uuid
from copy import deepcopy
from traces import simplify
from stackup import (
    COPPER,
    DIELECTRICS,
    MASK_TRACE,
    MASK_DK,
    PAIR_WIDTH,
    RF_WIDTH,
    THICKNESS,
)
from collections import defaultdict
from design import parts, get, dumps, Path, corners, V, G, W, H, loads


PAIR_SIGNALS = set("USB_P USB_N UPLUS UMINUS DSI_D0P DSI_D0N DSI_CLKP DSI_CLKN".split())
RF_SIGNALS = set(
    "WIFI2 WIFI5 HI LO WLAN GNSS_RF TXLF RXLF ANT868 LF2 LF3 LF4 LF_RX".split()
)


def uid(s):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "phc-rev-a/" + s))


root = uid("root")
base = Path("hardware")


def save(ext, data):
    (base / ("PHC." + ext)).write_text(data)


def xy(x, y):
    return f"{x + 60:.5f} {y + 50:.5f}"


def side(p):
    return "B" if p.back else "F"


def partname(p):
    return "PHC:" + p.name


def courtyard(p):
    w, h = (k / 2 for k in p.box[:2])
    for a in p.pads:
        _, x, y, *rot = get(a, "at")
        _, u, v = get(a, "size")
        if rot and rot[0] % 180:
            u, v = v, u
        w = max(w, abs(x) + u / 2)
        h = max(h, abs(y) + v / 2)
    w = round(w + 0.05, 4)
    h = round(h + 0.05, 4)
    if p.name.startswith("U.FL"):
        # Coax land on left only, with short rows for the ground tabs.
        pts = [
            (-2.1, -0.55),
            (-1.55, -0.55),
            (-1.55, -1.55),
            (-1.15, -1.55),
            (-1.15, -2.05),
            (1.15, -2.05),
            (1.15, -1.55),
            (1.55, -1.55),
            (1.55, 1.55),
            (1.15, 1.55),
            (1.15, 2.05),
            (-1.15, 2.05),
            (-1.15, 1.55),
            (-1.55, 1.55),
            (-1.55, 0.55),
            (-2.1, 0.55),
        ]
    else:
        pts = [(-w, -h), (-w, h), (w, h), (w, -h)]
    return "".join(
        f'(fp_line(start {a} {b})(end {c} {d})(stroke(width 0.05)(type default))(layer "{side(p)}.CrtYd"))'
        for (a, b), (c, d) in zip(pts, pts[1:] + pts[:1])
    )


def stack():
    pieces = [
        f'(stackup (layer "F.SilkS"(type "Top Silk Screen"))(layer "F.Paste"(type "Top Solder Paste"))(layer "F.Mask"(type "Top Solder Mask")(color "Green")(thickness {MASK_TRACE})(epsilon_r {MASK_DK}))'
    ]
    for i, layer in enumerate(("F", "In1", "In2", "In3", "In4", "B")):
        pieces.append(f'(layer "{layer}.Cu"(type "copper")(thickness {COPPER[i]}))')
        if i < 5:
            material, t, dk = DIELECTRICS[i]
            pieces.append(
                f'(layer "dielectric {i + 1}"(type "{"core" if i % 2 else "prepreg"}")(thickness {t})(material "FR4 {material}")(epsilon_r {dk})(loss_tangent 0.02))'
            )
    pieces.append(
        f'(layer "B.Mask"(type "Bottom Solder Mask")(color "Green")(thickness {MASK_TRACE})(epsilon_r {MASK_DK}))(layer "B.Paste"(type "Bottom Solder Paste"))(layer "B.SilkS"(type "Bottom Silk Screen"))(copper_finish "ENIG")(dielectric_constraints yes))'
    )
    return "".join(pieces)


def generate():
    (base / "PHC.pretty").mkdir(exist_ok=True)
    (base / "fp-lib-table").write_text(
        '(fp_lib_table\n (version 7)\n (lib (name "PHC")(type "KiCad")(uri "${KIPRJMOD}/PHC.pretty")(options "")(descr "PHC Rev C")))'
    )
    nets = sorted(set(n for p in parts for n in p.nets.values()) - {"-"})
    nc = {
        (p.ref, i): f"unconnected-({p.ref}-"
        + (p.pins[i] + "-" if p.pins else "")
        + f"Pad{i})"
        for p in parts
        for i, v in p.nets.items()
        if v == "-"
    }
    nets.extend(nc.values())
    ids = {n: i + 1 for i, n in enumerate(nets)}

    def net(n):
        return f'(net {ids[n]} "{n}")' if n in ids else ""

    layers = ["F.Cu", "In2.Cu", "B.Cu", "In3.Cu"]
    board = [
        f'(kicad_pcb (version 20241229)(generator "pcbnew")(general(thickness {THICKNESS}))(paper "A4")',
        '(layers (0 "F.Cu" signal)(4 "In1.Cu" power)(6 "In2.Cu" signal)(8 "In3.Cu" power)(10 "In4.Cu" power)(2 "B.Cu" signal)(9 "F.Adhes" user "F.Adhesive")(11 "B.Adhes" user "B.Adhesive")(13 "F.Paste" user)(15 "B.Paste" user)(5 "F.SilkS" user "F.Silkscreen")(7 "B.SilkS" user "B.Silkscreen")(1 "F.Mask" user)(3 "B.Mask" user)(25 "Edge.Cuts" user)(31 "F.CrtYd" user "F.Courtyard")(29 "B.CrtYd" user "B.Courtyard")(35 "F.Fab" user)(33 "B.Fab" user))',
        "(setup "
        + stack()
        + " (capping yes)(filling yes)(pad_to_mask_clearance 0)(aux_axis_origin 60 50))",
        *(net(n) for n in nets),
    ]
    terminals = set()
    tasks = []
    obs = []
    # Keep the centre of each U.FL body free of copper on all layers, outside the launch.
    for port in (p for p in parts if p.ref in {"J1", "J2", "J3"}):
        x, y = port.x, port.y
        obs.append(f"P -1 -1 {x} {y} 0 1.5 1.5 0")
        points = " ".join(
            f"(xy {xy(x + dx, y + dy)})"
            for dx, dy in [(-0.75, -0.75), (0.75, -0.75), (0.75, 0.75), (-0.75, 0.75)]
        )
        board.append(
            f'(zone(net 0)(net_name "")(layers "*.Cu")(hatch edge 0.3)(connect_pads(clearance 0))(min_thickness 0.1)(keepout(tracks not_allowed)(vias not_allowed)(pads not_allowed)(copperpour not_allowed)(footprints allowed))(fill(thermal_gap 0.3)(thermal_bridge_width 0.3))(polygon(pts {points})))'
        )
    # Reserve the feed corridors on the deeper signal layers.
    for x, y, w, h in [
        (14.25, 4.3, 2.5, 0.9),
        (13, 7.6, 2.5, 3.5),
        (55, 5.5, 1.6, 0.25),
        (15.5, 24.8, 0.25, 2.65),
        (13, 29.5, 0.2, 6.25),
        (14.5, 29.5, 0.2, 6.25),
    ]:
        for l in (1, 2, 3):
            obs.append(f"P -1 {l} {x} {y} 0 {w} {h} 0")
    nodes = defaultdict(list)
    boxes = []
    for x, y in corners:
        board.append(
            f'(footprint "MountHole" (layer "F.Cu")(at {xy(x, y)})(attr exclude_from_pos_files exclude_from_bom board_only)(pad "" np_thru_hole circle(at 0 0)(size 4.2 4.2)(drill 4.2)(layers "*.Cu" "*.Mask")))'
        )
        obs.append(f"P -1 -1 {x} {y} 0 4.8 4.8 0")
    for p in parts:
        w, h, z = p.box
        s = side(p)
        props = f'(property "Reference" "{p.ref}"(at 0 0 {p.angle})(layer "{s}.Fab")(effects(font(size 0.52 0.52)(thickness 0.085)){"(justify mirror)" if p.back else ""}))(property "Value" "{p.value}"(at 0 {h / 2 + 1} {p.angle})(layer "{s}.Fab")(hide yes)(effects(font(size 0.5 0.5)(thickness 0.08)){"(justify mirror)" if p.back else ""}))'
        rect = f'(fp_rect (start {-w / 2} {-h / 2})(end {w / 2} {h / 2})(stroke(width 0.08)(type default))(fill none)(layer "{s}.Fab"))'
        rect += courtyard(p)
        attr = "through_hole" if p.ref == "J7" else "smd"
        board.append(
            f'(footprint "{partname(p)}"(layer "{s}.Cu")(uuid "{uid("pcb" + p.ref)}")(at {xy(p.x, p.y)} {p.angle}){props} (path "/{uid(p.ref)}")(attr {attr} {"dnp" if p.ref == "C95" else ""}) {rect}'
        )
        if p.paste:
            board.append(p.paste)
        (base / "PHC.pretty" / (p.name + ".kicad_mod")).write_text(
            f'(footprint "{p.name}"(version 20241229)(generator "pcbnew")(layer "F.Cu")(attr {attr})'
            + rect.replace("B.Fab", "F.Fab").replace("B.CrtYd", "F.CrtYd")
            + p.model
            + "\n"
            + p.paste
            + "\n".join(map(dumps, p.pads))
            + ")"
        )
        for pad in deepcopy(p.pads):
            at = get(pad, "at")
            a, b = at[1:3]
            u, v = get(pad, "size")[1:]
            rot = at[3] if len(at) == 4 else 0
            if p.back:
                b = -b
                at[2] = b
                rot = -rot
                ls = get(pad, "layers")
                ls[1:] = [l.replace("F.", "B.") for l in ls[1:]]
            theta = math.radians(p.angle)
            x = round(p.x + a * math.cos(theta) + b * math.sin(theta), 5)
            y = round(p.y + b * math.cos(theta) - a * math.sin(theta), 5)
            rot += p.angle
            if rot % 180:
                u, v = v, u
            at[3:] = [rot]
            name = p.nets.get(pad[1], "-")
            if name != "-":
                pad.append(loads(net(name)))
            elif pad[1]:
                pad.append(loads(net(nc[p.ref, pad[1]])))
            board.append(dumps(pad))
            if not any("Cu" in str(z) for z in get(pad, "layers")):
                continue
            l = -1 if get(pad, "drill") else 2 if p.back else 0
            n = ids.get(name, -1)
            obs.append(f"P {n} {l} {x} {y} 0 {u} {v} 0")
            if p.ref == "MK1" and pad[1] == "3":
                obs.append(f"P {n} 0 69 45.71 0 1.7 1.7 0")
            for r, d, e, w0, h0, k in boxes:
                if (
                    r != p.ref
                    and (l == k or min(k, l) < 0)
                    and abs(x - d) < (u + w0) / 2 + 0.108
                    and abs(y - e) < (v + h0) / 2 + 0.108
                ):
                    print("near", r, p.ref, x, y)
            boxes.append((p.ref, x, y, u, v, l))
            if n > 0 and (l >= 0 or name not in [G, V]):
                pt = (x, y, max(0, l))
                terminals.add(
                    (
                        str(n),
                        max(0, l),
                        math.floor(x * 20 + 0.5),
                        math.floor(y * 20 + 0.5),
                    )
                )
                if (p.ref == "U4" and pad[1] in ("6", "39")) or (
                    p.ref in ("C8", "C10") and name == G
                ):
                    tasks.append((-1, 0, f"V {n} 0 {x} {y} 0 0 0 0"))
                    continue
                if p.ref == "U6" and pad[1] in ("20", "21", "22", "23", "24"):
                    tasks.append((-2, 0, f"F {n} 0 {x} {y} 0 17.25 {y} 0"))
                    tasks.append((-1, 0, f"V {n} 0 17.25 {y} 0 0 0 0"))
                    pt = (17.25, y, 1)
                if (
                    p.ref == "U1"
                    and pad[1] != "105"
                    and name
                    not in (
                        "XP",
                        "XN",
                        "FLASH_Q",
                        "FLASH_D",
                        "FLASH_CK",
                        "FLASH_HD",
                        "FLASH_WP",
                        "FLASH_CS",
                        "DSI_D0P",
                        "DSI_D0N",
                        "DSI_CLKP",
                        "DSI_CLKN",
                    )
                ):
                    # Alternate inward and outward fanout for the 0.35 mm pitch QFN.
                    offset = (
                        1.25
                        if int(pad[1]) % 26 == 0
                        else 0.8
                        if int(pad[1]) % 2
                        else -0.75
                    )
                    vx = x + (
                        math.copysign(1, x - p.x) * offset if abs(x - p.x) > 4.7 else 0
                    )
                    vy = y + (
                        math.copysign(1, y - p.y) * offset if abs(y - p.y) > 4.7 else 0
                    )
                    tasks.append((-2, 0, f"F {n} 0 {x} {y} 0 {vx} {vy} 0"))
                    tasks.append((-1, 0, f"V {n} 0 {vx} {vy} 0 0 0 0"))
                    if name in (G, V):
                        continue
                    dx = math.copysign(1, x - p.x) if abs(x - p.x) > 4.7 else 0
                    dy = math.copysign(1, y - p.y) if abs(y - p.y) > 4.7 else 0
                    ex = x + dx * 3.1
                    ey = y + dy * 3.1
                    plane = 1 if offset < 0 else 2
                    tasks.append(
                        (-0.5, 0, f"F {n} {plane} {vx} {vy} {plane} {ex} {ey} 0")
                    )
                    pt = (ex, ey, plane)
                if pt not in nodes[name]:
                    nodes[name].append(pt)
        board.append(p.model + ")")
    for name, pts in nodes.items():
        n = ids[name]
        if name in (G, V):
            for x, y, l in pts:
                tasks.append(
                    (
                        2.5 if 64 < x < 68 or (26 < x < 27 and y <= 18) else 4,
                        0,
                        f"G {n} {l} {x} {y} 0 0 0 2",
                    )
                )
            continue
        assert len(pts) > 1, (name, pts)
        if name == "WLAN":
            path = [(13, 5.2), (13, 4.8), (13.95, 3.85), (15.5, 3.85)]
            for (x, y), (a, b) in zip(path, path[1:]):
                tasks.append((-0.2, 0, f"F {n} 0 {x} {y} 0 {a} {b} 1"))
            continue
        tree = [pts.pop(0)]
        while pts:
            dist, (x, y, l), (a, b, m) = min(
                (math.dist(i, j), i, j) for i in pts for j in tree
            )
            tree.append((x, y, l))
            pts.remove((x, y, l))
            rf = (
                name
                in "WIFI2 WIFI5 HI LO WLAN RF_VDD GNSS_RF TXLF RXLF VPA ANT868 LF2 LF3 LF4 LF_RX".split()
            )
            wide = name in "BAT SYS VBUS L_IN L_OUT SW_HP HP".split()
            local = name in "MAG_CAP HREG XP XN LXP LXN WXP WXT WXN LX_A LX_B".split()
            priority = (
                0
                if rf or local
                else 1
                if wide
                or name.startswith(("DSI_", "FLASH_", "USB_", "UPLUS", "UMINUS"))
                else 2
                if name in ("VDCC", "VPAX", "DPHY", "VFLASH", "PSRAM", "MIA_LINK")
                else 3
                if dist < 5
                else 5
            )
            if name == "FLASH_HD":
                priority = 0.6
            if name == "FLASH_Q":
                priority = 0.55
            if name in ("PAD5", "SD1", "SDCLK"):
                priority = 4.8
            if name in ("DIN", "LCD_RST", "LCD_EN"):
                priority = 4.25 if name == "LCD_EN" else 4.5
            if name in ("LR_CS", "LR_RST"):
                priority = 4.85
            if name == "LCD_TE":
                priority = 4.86
            if name in ("LR_MOSI", "WAKE", "BCLK", "LR_MISO", "LR_IRQ", "UP", "WS"):
                priority = 4.7
            if name.startswith("NAND_"):
                priority = 4.05
            if name == "WAKE":
                priority = 4.1
            k = (
                3
                if wide
                else 1
                if rf or local or priority == 2 or name.startswith(("SPK", "HAPTIC_"))
                else 0
            )
            op = "F" if rf or local else "R"
            tasks.append((priority, dist, f"{op} {n} {l} {x} {y} {m} {a} {b} {k}"))
    for x, y, a, b in [
        (26.35, 28.05, 25.52, 30),
        (29.4, 18.35, 28.52, 16.7),
        (30.8, 28.15, 31.85, 30.95),
    ]:
        tasks.append((8, 0, f"R {ids[V]} 0 {x} {y} 0 {a} {b} 1"))
    for x, y in (
        [(a, b) for a in [10.35, 15.65, 13] for b in range(4, 10)]
        + [(a, b) for a in (12.3, 13.85, 14.7, 15.55) for b in (3.15, 4.65)]
        + [(a, b) for a in (14.8, 16.25) for b in (23.6, 24.5, 25.5)]
        + [(a, b) for a in [11, 17.5] for b in range(23, 33)]
        + [(a, b) for a in [54.7, 55.6, 56.5] for b in [4.7, 6.3]]
        + [(a, b) for a in [13.9, 15.1, 16.3, 17.5, 18.7] for b in [22.6, 25.3]]
    ):
        tasks.append((9, 0, f"S {ids[G]} 0 {x} {y} 0 0 0 0"))
    for cx, cy, dx, dy in [
        (14, 13, 1.3, 1.3),
        (14, 37, 1, 1),
        (59, 35, 0.55, 0.55),
        (54, 41, 0.45, 1.2),
        (39, 40, 0.36, 0.36),
    ]:
        for x in [cx - dx, cx + dx]:
            for y in [cy - dy, cy + dy]:
                tasks.append((10, 0, f"H {ids[G]} 0 {x} {y} 0 0 0 0"))
    work = "\n".join(obs + [t for _, _, t in sorted(tasks)]) + "\n"
    result = subprocess.run(
        [sys.argv[1]], input=work, capture_output=True, text=True, check=True
    )
    for line in result.stderr.splitlines():
        f = line.split()
        print(f[0], nets[int(f[1]) - 1], *f[2:])
    for line in simplify(result.stdout, terminals, {str(ids[V]), str(ids[G])}):
        kind, i, *rest = line.split()
        name = nets[int(i) - 1]
        if kind == "T":
            l, x, y, a, b, w = rest
            if name in RF_SIGNALS:
                if l != "0" or float(w) < RF_WIDTH:
                    raise ValueError((name, rest))
                w = str(RF_WIDTH)
            if name in PAIR_SIGNALS and layers[int(l)] in ("F.Cu", "B.Cu"):
                w = str(PAIR_WIDTH)
            board.append(
                f'(segment(start {xy(int(x) / 20, int(y) / 20)})(end {xy(int(a) / 20, int(b) / 20)})(width {w})(layer "{layers[int(l)]}")(net {i}))'
            )
        else:
            x, y = rest
            board.append(
                f'(via(at {xy(int(x) / 20, int(y) / 20)})(size 0.35)(drill 0.20)(filling yes)(capping yes)(layers "F.Cu" "B.Cu")(net {i}))'
            )
    for layer in ("In2.Cu", "F.Cu"):
        board.append(
            f'(zone (net {ids["HP"]})(net_name "HP")(layer "{layer}")(hatch edge 0.5)(connect_pads yes(clearance 0.16))(min_thickness 0.2)(fill yes(thermal_gap 0.3)(thermal_bridge_width 0.3))(polygon(pts(xy 83 66)(xy 107 66)(xy 107 83)(xy 83 83))))'
        )
    for layer, name in [("In1.Cu", G), ("In3.Cu", V), ("In4.Cu", G)]:
        board.append(
            f'(zone (net {ids[name]})(net_name "{name}")(layer "{layer}")(hatch edge 0.5)(connect_pads yes(clearance 0.14))(min_thickness 0.12)(fill yes(thermal_gap 0.3)(thermal_bridge_width 0.3))(polygon(pts(xy 61 51)(xy 137 51)(xy 137 101)(xy 61 101))))'
        )
    for x, y in corners:
        sx = 1 if x > W / 2 else -1
        sy = 1 if y > H / 2 else -1
        r = 2.65
        m = r / math.sqrt(2)
        board.append(
            f'(gr_arc(start {xy(x + sx * r, y)})(mid {xy(x + sx * m, y + sy * m)})(end {xy(x, y + sy * r)})(stroke(width 0.05)(type default))(layer "Edge.Cuts"))'
        )
        a, b = (
            (xy(x + sx * r, y), xy(x + sx * r, H - y))
            if sx == sy
            else (xy(x, y + sy * r), xy(W - x, y + sy * r))
        )
        board.append(
            f'(gr_line(start {a})(end {b})(stroke(width 0.05)(type default))(layer "Edge.Cuts"))'
        )
    for x, y in [
        (37.1, 18.65),
        (25.25, 9.2),
        (10.5, 9.55),
        (11.1, 34.1),
        (49.45, 4.45),
        (37, 38.1),
        (57.25, 33.2),
        (52.47, 38.85),
        (41.1, 10.45),
        (20.3, 42.65),
        (50.7, 20.5),
        (52.4, 34.35),
        (34.8, 3.3),
        (24.4, 3.9),
    ]:
        board.append(
            f'(gr_circle(center {xy(x, y)})(end {xy(x + 0.16, y)})(stroke(width 0.1)(type default))(fill yes)(layer "F.SilkS"))'
        )
    for x, y, t in [
        (29.4, 39.5, "PHC-01  REV C"),
        (43, 46, "1   2   3   4   5   G   +"),
        (55, 27, "+    T    -"),
        (59, 25.25, "LRA"),
        (19.8, 4, "J1"),
        (12, 21.25, "J2"),
        (61, 5.5, "J3"),
    ]:
        board.append(
            f'(gr_text "{t}" (at {xy(x, y)})(layer "F.SilkS")(effects(font(size 0.8 0.8)(thickness 0.13))))'
        )
    save("kicad_pcb", "\n".join(board) + ")\n")
    save(
        "kicad_pro",
        json.dumps(
            {
                "meta": {"filename": "PHC.kicad_pro", "version": 1},
                "board": {
                    "design_settings": {
                        "rules": {
                            "min_clearance": 0.1,
                            "min_track_width": 0.1,
                            "min_via_diameter": 0.35,
                            "min_via_annular_width": 0.075,
                            "min_through_hole_diameter": 0.20,
                            "min_hole_clearance": 0.15,
                            "min_hole_to_hole": 0.2,
                            "min_copper_edge_clearance": 0.25,
                            "solder_mask_min_width": 0.075,
                        }
                    }
                },
                "net_settings": {
                    "classes": [
                        {
                            "name": "Default",
                            "clearance": 0.1,
                            "track_width": 0.15,
                            "via_diameter": 0.35,
                            "via_drill": 0.20,
                            "diff_pair_width": 0.1,
                            "diff_pair_gap": 0.15,
                        }
                    ],
                    "meta": {"version": 3},
                },
            },
            indent=2,
        ),
    )
    with (base / "parts.csv").open("w") as stream:
        out = csv.writer(stream, lineterminator="\n")
        out.writerow("Ref Value Footprint Side X_mm Y_mm Angle Block".split())
        for p in parts:
            out.writerow([p.ref, p.value, p.name, side(p), p.x, p.y, p.angle, p.group])


if __name__ == "__main__":
    generate()
