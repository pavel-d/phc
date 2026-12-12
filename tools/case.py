"""All dimensions in mm. Origin on back at lower left as seen through the glass."""

import json
import cadquery as cq
import trimesh
import numpy as np
from stackup import MIDPLANE, THICKNESS
from design import parts, W, H, corners, Path, get

out = Path("mechanical")
asm = cq.Assembly(name="PHC-01")
scene = trimesh.Scene()
report = {}


def box(x, y, z, w, h, t, r=0):
    shape = cq.Workplane("XY").box(w, h, t, centered=(True, True, False))
    if r:
        shape = shape.edges("|Z").fillet(r)
    return shape.translate((x, y, z))


def cyl(x, y, z, d, h):
    return cq.Workplane("XY").circle(d / 2).extrude(h).translate((x, y, z))


def mesh(shape):
    verts, faces = shape.val().tessellate(0.025, 0.15)
    m = trimesh.Trimesh([v.toTuple() for v in verts], faces)
    m.merge_vertices()
    return m


def item(name, shape, col, layer, printable=False):
    assert shape.val().isValid(), name
    rgb = bytes.fromhex(col)
    asm.add(shape, name=name, color=cq.Color(*(i / 255 for i in rgb)))
    m = mesh(shape)
    m.visual.face_colors = np.array([*rgb, 255], dtype=np.uint8)
    scene.add_geometry(m, node_name=layer + "_" + name, geom_name=name)
    if printable:
        # Keep the installed pose in the GLB when orienting the STL on the bed.
        m = m.copy()
        assert len(shape.solids().vals()) == 1 and m.is_volume and m.body_count == 1, (
            name
        )
        if name in ["bezel", "action"]:
            m.apply_transform(trimesh.transformations.rotation_matrix(np.pi, [1, 0, 0]))
        m.apply_translation(-m.bounds[0])
        m.export(out / (name + ".stl"))
        read = trimesh.load_mesh(out / (name + ".stl"))
        assert read.is_volume and read.body_count == 1
        report[name] = {
            "size_mm": read.extents.round(3).tolist(),
            "watertight": read.is_watertight,
            "volume_mm3": round(read.volume, 2),
        }


def shell(z, t):
    return box(39, 26, z, W, H, t, 4.25)


def inside(z, t):
    return box(39, 26, z, W - 2.4, H - 2.4, t, 3.05)


def turn(shape):
    return shape.rotate((0, 0, 0), (0, 0, 1), -90).translate((2, 52, 0))


graphite = "303236"
black = "15171b"
metal = "888b8f"
diffuser = "e2e3e0"
# Register both shells on the four through-board pilots.
rear = shell(0, 9.75).faces("<Z").edges().chamfer(0.62).cut(inside(1.2, 10))
front = shell(9.75, 4.25).faces(">Z").edges().chamfer(0.65).cut(inside(9.6, 3.35))
for x, y in corners:
    rear = (
        rear.union(cyl(x, y, 1.05, 5.15, 7.36))
        .union(cyl(x, y, 8.35, 3.65, 1.35))
        .cut(cyl(x, y, 2.05, 1.3, 8))
    )
    front = (
        front.union(cyl(x, y, 9.55, 5, 3.5))
        .cut(cyl(x, y, 9.45, 1.9, 6))
        .cut(cyl(x, y, 12.75, 3.45, 2))
        .cut(cyl(x, y, 9.4, 3.98, 0.65))
    )
# Seat on the black mask of the DO0241VMST07 cover, clear of the active area.
lens_x, lens_y = 37.58, 26
lens_w, lens_h = 61.56, 44.72
land = 1.10
throat_w, throat_h = lens_w - 2 * land, lens_h - 2 * land
flare = 0.65
# Flat on each left boss gives the lens 0.30 mm lateral clearance.
front = front.cut(box(lens_x, lens_y, 10.5, lens_w + 0.60, lens_h + 0.60, 2.45, 0.75))
front = front.cut(box(lens_x, lens_y, 12, throat_w, throat_h, 3, 2.7))
# Only the eight edges bounding the window at the exterior face.
rim = front.edges(
    cq.selectors.BoxSelector((7.8, 4.6, 13.99), (67.4, 47.4, 14.01), boundingbox=True)
)
assert rim.size() == 8
front = rim.chamfer(flare)
front = front.cut(box(72.5, 26, 12, 5.9, 9.5, 3, 1.52))
front = front.cut(cyl(69, 45.71, 12, 0.95, 3))
# Rear probe access directly above the five expansion signals, ground and 3V3.
for contact in range(7):
    rear = rear.cut(cyl(36 + 2 * contact, 48, -0.1, 1.35, 1.6))
# USB-C and card insertion apertures. Relief around the USB plug overmould.
rear = rear.cut(box(77.5, 35, 4.68, 4, 10.3, 4.23)).cut(
    box(78.1, 35, 3.55, 1.7, 12.4, 6)
)
rear = rear.cut(box(77, 14, 6.32, 4, 13.1, 2.32)).cut(cyl(80, 14, 5, 3.99 + 2, 4.4))
for j in range(5):
    rear = rear.cut(box(63 + 1.5 * j, 41, -0.2, 0.84, 6.6 - abs(2 - j) * 0.95, 2, 0.4))
# Key pockets open to the inside. The wider lip of each cap stays captive.
for y in (16, 36, 26):
    cut = box(0, y, 6.05, 4, 6.5, 2.88).union(box(1.35, y, 5.65, 1.45, 7.8, 3.67))
    rear = rear.cut(turn(cut) if y == 26 else cut)
# Broken locating ring for adhesive-mounted 8 mm LRA, lead exit faces J9.
cradle = cyl(65.5, 26.4, 1.1, 10, 1.8).cut(cyl(65.5, 26.4, 1, 8.5, 2.1))
rear = rear.union(cradle.cut(box(62.5, 23.5, 0, 5.4, 5.8, 4)))
# Shallow locating rim and relief for cell adhesive.
rear = rear.union(box(35.5, 25, 1.15, 29, 5, 1.0, 0.8))
action = box(72.5, 26, 12.56, 5.42, 9, 1.72, 1.35).faces(">Z").edges().chamfer(0.25)
action = action.union(box(72.5, 26, 12.05, 6.9, 10.5, 0.66, 1.5)).union(
    cyl(72.5, 26, 11.21, 2.5, 1.1)
)
key = box(0.21, 0, 6.34, 1.17, 5.95, 2.3, 0.35).union(
    box(0.985, 0, 5.95, 0.43, 7.3, 3.05, 0.18)
)
up = key.translate((0, 36, 0))
down = key.translate((0, 16, 0))
for y in [16, 36]:
    slot = box(-0.36, y, 7.3, 0.35, 1.72, 0.36)
    if y == 36:
        up = up.cut(slot).cut(box(-0.36, y, 6.64, 0.35, 0.36, 1.68))
    else:
        down = down.cut(slot)
power = turn(key.translate((0, 26, 0))).cut(box(28, 52.2, 5.5, 9, 0.9, 4))
glass = box(lens_x, lens_y, 10.95, lens_w, lens_h, 1.9, 1)
# The panel is offset toward the left-hand flex. The glass border is passive.
panel = box(37.13, 26, 12.85, 48.96, 36.72, 0.09, 0.4)
flex = box(37.6, 26, 9.6, 52, 38.72, 1.35, 0.8)
board = box(39, 26, MIDPLANE - THICKNESS / 2, 74.8, 48.8, THICKNESS, 2.65)
for x, y in corners:
    board = board.cut(cyl(x, y, 8, 4.2, 2))
board = board.cut(cyl(69, 45.71, 8, 0.5, 2))
cell = box(35.5, 25, 2.35, 34, 37, 4, 1.6)
lra = cyl(65.5, 26.4, 1.35, 8, 3.30).faces(">Z").edges().chamfer(0.19)
speaker = box(66.6, 41, 1.65, 12, 5.5, 3, 0.45)


# Installed thicknesses of the mounting layers. Keep the full grille clear.
def frame(x, y, z, w, h, t, r, iw, ih, ir):
    return box(x, y, z, w, h, t, r).cut(box(x, y, z - 0.01, iw, ih, t + 0.02, ir))


mounts = {
    "grilleTape": frame(66.6, 41, 1.2, 12.5, 8.2, 0.10, 1, 8.4, 7, 0.3),
    "baffle": frame(66.6, 41, 1.3, 12.5, 8.2, 0.15, 1, 10.2, 3.7, 0.8),
    "speakerSeal": frame(66.6, 41, 1.45, 11.8, 5.3, 0.20, 0.7, 10.2, 3.7, 0.8),
    "cellTape": box(35.5, 25, 2.15, 28, 4, 0.20, 0.5),
    "motorTape": cyl(65.5, 26.4, 1.2, 7.5, 0.15),
    "lensTape": frame(lens_x, lens_y, 12.85, 61.26, 44.42, 0.1, 1, 59.66, 42.82, 2.85),
}
radios = [
    ("ISM", box(28, 12.5, 1.21, 39, 15, 0.2, 0.7)),
    ("GNSS", box(33.6, 38, 1.21, 53, 18, 0.24, 0.7)),
    ("WLAN", box(65, 13, 1.21, 6.4, 15.4, 0.25, 0.5)),
]
for name, sh, col in [
    ("bezel", front, graphite),
    ("tray", rear, "26292e"),
    ("action", action, diffuser),
    ("plus", up, "66696e"),
    ("minus", down, "66696e"),
    ("sleep", power, black),
]:
    item(name, sh, col, "cap" if name not in ("tray", "bezel") else name, True)
item("glass", glass, "090c10", "glass")
item("active", panel, "0b3438", "glass")
tail = box(7.8, 26, 10.32, 7.5, 6.8, 0.15, 0.32)
item("tail", tail, "b37843", "glass")
item("COF", flex, "171b20", "glass")
item("carrier", board, "106044", "pcb")
item("cell", cell, "aab0b2", "battery")
item("speaker", speaker, black, "battery")
item("LRA", lra, "aaaeb2", "tray")
for name, shape in mounts.items():
    item(name, shape, "d8c8a1" if name == "baffle" else "595451", "mount")
for n, s in radios:
    item(n, s, "cb8637", "tray")
for i, (x, y) in enumerate(corners):
    screw = cyl(x, y, 2.75, 1.6, 10.2).union(
        cyl(x, y, 12.75, 3.05, 1.08).faces(">Z").edges().chamfer(0.22)
    )
    for w, h in [(0.36, 1.85), (1.85, 0.36)]:
        screw = screw.cut(box(x, y, 13.38, w, h, 0.65))
    item("M1_6_" + str(i + 1), screw, "777a7e", "screws")
# Test positive-volume intersections in the installed position.
objects = dict(
    tray=rear,
    bezel=front,
    cell=cell,
    speaker=speaker,
    LRA=lra,
    tail=tail,
    glass=glass,
    COF=flex,
    board=board,
    action=action,
    up=up,
    down=down,
    power=power,
    **mounts,
    **dict(radios),
)
for p in parts:
    w, h, z = p.box
    if p.angle % 180:
        w, h = h, w
    seat = MIDPLANE + THICKNESS / 2 if p.back else MIDPLANE - THICKNESS / 2 - z
    body = box(p.x, p.y, seat, w, h, z)
    objects[p.ref] = body
    col = {
        "C": "ad8360",
        "R": "383b3f",
        "D": "ee8020",
        "J": "a6acaf",
        "Y": "c1c4c6",
        "T": "e6b354",
        "S": "9c9d97",
        "L": "68645b",
    }.get(p.ref[0], "242629")
    item(p.ref, body, col, "pcb")
    if p.ref == "D1":
        package = cq.Assembly(name="WS2812B_2020_V6")
        package.add(
            box(0, 0, 0.04, 2, 2, 0.24),
            name="ceramic",
            color=cq.Color(0.92, 0.91, 0.86),
        )
        package.add(
            box(0, 0, 0.28, 1.32, 2, 0.56, 0.08),
            name="lens",
            color=cq.Color(0.84, 0.85, 0.82),
        )
        for pad in p.pads:
            _, x, y = get(pad, "at")[:3]
            package.add(
                box(x * 0.87, -y, 0, 0.4, 0.7, 0.05),
                name="pad" + pad[1],
                color=cq.Color(0.83, 0.72, 0.44),
            )
        package.export("hardware/" + p.name + ".step")
    if p.ref in (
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
    ):
        a, b = p.box[:2]
        model = box(0, 0, 0, a, b, z).faces(">Z").edges().chamfer(0.08)
        package = cq.Assembly(name=p.ref)
        if a >= 3 and b >= 3 or p.ref == "U14":
            model = model.cut(cyl(-a / 2 + 0.55, b / 2 - 0.55, z - 0.055, 0.37, 0.15))
            for i, land in enumerate(p.pads):
                if not land[1]:
                    continue
                _, dx, dy, *rot = get(land, "at")
                _, du, dv = get(land, "size")
                if rot and rot[0] % 180:
                    du, dv = dv, du
                if max(du, dv) > 1:
                    continue
                lead = box(dx, -dy, 0, du * 0.8, dv * 0.8, 0.12)
                package.add(
                    lead, name="land" + str(i), color=cq.Color(0.78, 0.73, 0.61)
                )
        package.add(model, name="moulding", color=cq.Color(0.12, 0.13, 0.14))
        package.export("hardware/" + p.name + ".step")
hits = []
bounds = {n: s.val().BoundingBox() for n, s in objects.items()}
for i, (n, s) in enumerate(objects.items()):
    for k, q in list(objects.items())[:i]:
        a, b = bounds[n], bounds[k]
        if any(
            min(getattr(a, d + "max"), getattr(b, d + "max"))
            - max(getattr(a, d + "min"), getattr(b, d + "min"))
            < 0.0001
            for d in "xyz"
        ):
            continue
        vol = s.val().intersect(q.val()).Volume()
        if vol > 0.00001:
            hits.append((n, k, round(vol, 5)))
report["intersections_mm3"] = hits
Path("checks/mechanical.json").write_text(json.dumps(report, indent=2))
print(report, flush=True)
asm.export(str(out / "PHC.step"))
scene.export(str(out / "PHC.glb"))
assert not hits, hits
