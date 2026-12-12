"""Build a display mesh from the checked KiCad STEP, external case solids and as-routed board."""

from pathlib import Path
import cadquery as cq
import numpy as np
import trimesh as tm
from release import fields, field, loads, hardware
from design import parts
from stackup import MIDPLANE, THICKNESS
import math

dest = Path("mechanical/PHC.glb")
base = tm.load_scene(dest)
pcb = loads((hardware / "PHC.kicad_pcb").read_text())
components = {p.ref: p for p in parts}
references = [
    fields(fp, "property")[0][2]
    for fp in fields(pcb, "footprint")
    if fields(fp, "model") and fields(fp, "property")[0][2] != "C95"
]
solids = list(cq.importers.importStep(str(hardware / "PHC-board.step")).val())
assert len(solids) == len(references) + 1 == 199
scene = tm.Scene()


def put(name, m, col=None):
    if col:
        m.visual.vertex_colors = np.tile(
            [*bytes.fromhex(col), 255], (len(m.vertices), 1)
        )
    scene.add_geometry(m, node_name=name, geom_name=name.split("_", 1)[1])


for node in base.graph.nodes_geometry:
    transform, g = base.graph[node]
    if node.startswith("pcb_") and g in references + ["C95"]:
        continue
    if node.startswith(("wire_", "detail_")):
        continue
    m = base.geometry[g].copy()
    m.apply_transform(transform)
    put(node, m)
offset = MIDPLANE + solids[-1].BoundingBox().center.z
for ref, shape in zip(references, solids[:-1]):
    p = components[ref]
    cen = shape.BoundingBox().center
    if math.hypot(cen.x - p.x, -cen.y - p.y) > 0.9:
        raise ValueError((ref, cen))
    pieces = []
    for body in shape.Solids():
        verts, faces = body.tessellate(0.012, 0.24)
        v = np.array([a.toTuple() for a in verts]) * [1, -1, -1] + [0, 0, offset]
        m = tm.Trimesh(v, faces, process=False)
        col = {
            "C": "b48858",
            "D": "363636",
            "R": "252523",
            "L": "37373b",
            "Y": "c5c4b5",
            "J": "bcc2bc",
            "S": "9a9da0",
        }.get(ref[0], "1c1e20")
        if ref == "D1":
            col = "ffaf44"
        if ref in ["J1", "J2", "J3"]:
            col = "dfbd78"
        if ref[0] in "RC":
            # Tin end caps, also on vendor STEP parts represented by one solid.
            edge = np.abs(v[:, 1] - p.y) if p.angle % 180 else np.abs(v[:, 0] - p.x)
            colors = np.tile([*bytes.fromhex(col), 255], (len(v), 1))
            colors[edge > 0.35 * p.box[0]] = [201, 204, 205, 255]
            m.visual.vertex_colors = colors
        else:
            if ref[0] == "U" and body.BoundingBox().zlen < 0.25:
                col = "cdb886"
            m.visual.vertex_colors = np.tile([*bytes.fromhex(col), 255], (len(v), 1))
        pieces.append(m)
    put("pcb_" + ref, tm.util.concatenate(pieces))
# Build conductive surface relief. Track widths, positions and vias come from the saved design.
surface = THICKNESS / 2 + 0.009
for layer, z in (("F.Cu", MIDPLANE - surface), ("B.Cu", MIDPLANE + surface)):
    verts = []
    faces = []

    def polygon(points):
        off = len(verts)
        verts.extend((x, y, z) for x, y in points)
        for i in range(1, len(points) - 1):
            faces.append(
                (off, off + i, off + i + 1)
                if layer == "B.Cu"
                else (off, off + i + 1, off + i)
            )

    for seg in fields(pcb, "segment"):
        if field(seg, "layer") != layer:
            continue
        a, b = [np.array(fields(seg, k)[0][1:3]) - [60, 50] for k in ("start", "end")]
        d = b - a
        v = np.array([-d[1], d[0]]) * field(seg, "width") / (2 * np.linalg.norm(d))
        polygon([a - v, b - v, b + v, a + v])
    for via in fields(pcb, "via"):
        x, y = fields(via, "at")[0][1:3]
        polygon(
            [
                (x - 60 + 0.175 * math.cos(a), y - 50 + 0.175 * math.sin(a))
                for a in np.arange(10) * math.pi / 5
            ]
        )
    put("pcb_tracks" + layer[0], tm.Trimesh(verts, faces, process=False), "39a36a")
# Illustrative short pigtail routes, coloured by feed for the presentation.
from scipy.interpolate import CubicSpline

tips = []


def cable(name, path, r, color):
    # Transport the ring normal along the spline for a continuous jacket.
    spline = CubicSpline(np.arange(len(path)), path, bc_type="natural")
    start = 0
    if name.startswith(("pack", "motor", "speaker")):
        # Leave a short exposed end at each board land in the exploded view.
        start = 0.49 / np.linalg.norm(spline(0, 1))
        tips.append(
            tm.creation.cylinder(
                radius=r * 0.64, segment=[path[0], spline(start)], sections=12
            )
        )
    t = np.linspace(start, len(path) - 1, 55)
    tangent = tm.unitize(spline(t, 1))
    axis = np.eye(3)[np.argmin(abs(tangent[0]))]
    angles = np.arange(12) * np.pi / 6
    rings = []
    for center, direction in zip(spline(t), tangent):
        axis = tm.unitize(axis - direction * np.dot(direction, axis))
        rings.append(
            center
            + r
            * (
                np.outer(np.cos(angles), axis)
                + np.outer(np.sin(angles), np.cross(direction, axis))
            )
        )
    indices = np.arange(len(rings) * len(angles)).reshape(len(rings), -1)
    a, b = indices[:-1], np.roll(indices[:-1], -1, axis=1)
    c, d = a + len(angles), b + len(angles)
    faces = np.stack([a, b, c, b, d, c], axis=-1).reshape(-1, 3)
    tube = tm.Trimesh(np.vstack(rings), faces, process=False)
    if not tm.repair.fill_holes(tube, use_fan=True):
        raise ValueError(name)
    tube = tm.graph.smooth_shade(tube, angle=np.radians(48), facet_minarea=None)
    put("wire_" + name, tube, color)


for ref, end, color in [
    (
        "J1",
        [
            (20, 3.85, 5.3),
            (34, 3.95, 3.65),
            (56, 4.4, 2.7),
            (63, 5.7, 1.96),
            (65, 7, 1.55),
        ],
        "63e7f7",
    ),
    (
        "J2",
        [(14.7, 22.5, 5.3), (11.5, 22.2, 3.7), (10.4, 20, 2.3), (10.4, 18, 1.53)],
        "ff9031",
    ),
    (
        "J3",
        [
            (56, 7.8, 5.3),
            (54.7, 15, 3.5),
            (54.9, 24, 2.5),
            (56, 28, 1.95),
            (56, 31, 1.58),
        ],
        "c5ef76",
    ),
]:
    p = components[ref]
    plug = tm.creation.cylinder(
        radius=1.16, height=0.58, sections=32
    ).apply_translation([p.x, p.y, 5.74])
    put("wire_plug" + ref, plug, "efc279")
    cable(ref, [(p.x, p.y, 5.6)] + end, 0.39, color)
for i, col in enumerate(("b13428", "edb139", "28292b")):
    x = 53 + 2 * i
    cable(
        "pack" + str(i),
        [
            (x, 30, 8.25),
            (x, 29, 6.9),
            (x - 0.4, 28 - i, 4.65),
            (52.5, 27 - i, 4.25),
            (52.1, 27 - i, 4.25),
        ],
        0.25,
        col,
    )
for i in range(2):
    cable(
        "motor" + str(i),
        [
            (59, 21 + 2 * i, 8.25),
            (58.6, 20.85 + 1.5 * i, 5.7),
            (59.36, 21.1 + 0.98 * i, 2.92),
            (60.55, 21.7 + 0.84 * i, 2.13),
            (62.04 - 0.62 * i, 22.82 + 0.74 * i, 2.08),
        ],
        0.16,
        ("235998", "c33428")[i],
    )
    cable(
        "speaker" + str(i),
        [
            (43, 39 + 2 * i, 8.3),
            (45, 39.3 + 1.3 * i, 7.24),
            (50, 41 + 0.95 * i, 6.9),
            (57, 43.74 + 0.82 * i, 5.6),
            (60.64 + 6 * i, 44.21 + 1.06 * i, 4.68),
            (61.72 + 9.08 * i, 43.82 + 1.25 * i, 4.3),
            (61.88 + 9.44 * i, 43.03, 4.08),
        ],
        0.16,
        ("222526", "c33428")[i],
    )
put("battery_tips", tm.util.concatenate(tips), "c9ced2")
from finish import finish

dest.write_bytes(finish(scene))
print(
    len(scene.geometry),
    "meshes",
    sum(len(m.faces) for m in scene.geometry.values()),
    "faces",
)
