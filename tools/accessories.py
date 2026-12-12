"""Rear accessories for the viewing model, in installed CAD coordinates (mm)."""

import cadquery as cq
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter
import trimesh as tm
from trimesh.visual import TextureVisuals
from trimesh.visual.material import PBRMaterial


def body(x, y, bottom, width, length, height, corner, roll=0):
    part = cq.Workplane("XY").box(width, length, height)
    if corner:
        part = part.edges("|Z").fillet(corner)
    if roll:
        part = part.edges("not |Z").fillet(roll)
    return part.translate((x, y, bottom + height / 2))


def mesh(part):
    vertices, faces = part.val().tessellate(0.012, 0.55)
    result = tm.Trimesh([v.toTuple() for v in vertices], faces)
    result.update_faces(result.nondegenerate_faces())
    result.remove_unreferenced_vertices()
    return result


def add(scene, name, shapes, color, roughness, metal=0, **maps):
    pieces = [s if isinstance(s, tm.Trimesh) else mesh(s) for s in shapes]
    part = tm.graph.smooth_shade(
        tm.util.concatenate(pieces), angle=np.radians(38), facet_minarea=None
    )
    _ = part.vertex_normals
    uv = None
    if maps:
        uv = np.clip(
            (part.vertices[:, :2] - part.bounds[0, :2]) / part.extents[:2], 0.002, 0.998
        )
        # Only the outward face carries printing.
        uv[part.vertices[:, 2] < part.bounds[:, 2].mean(), 0] = 0.002
    material = PBRMaterial(
        name=name, roughnessFactor=roughness, metallicFactor=metal, **maps
    )
    part.visual = TextureVisuals(material=material, uv=uv)
    rgb = np.array(list(bytes.fromhex(color))) / 255
    linear = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    part.visual.vertex_attributes["color"] = np.tile(
        np.rint([*(255 * linear), 255]).astype("uint8"), (len(part.vertices), 1)
    )
    scene.add_geometry(part, node_name=name, geom_name=name)


def foil():
    # Fine creases gather along the folded edges of the pouch. Keep the
    # print flat so it stays legible as the studio lights sweep across it.
    random = np.random.default_rng(37)
    y, x = np.mgrid[-1:1:320j, -1:1:288j]
    edge = np.maximum(abs(x), abs(y)) ** 5
    wrinkles = gaussian_filter(random.normal(size=x.shape), (2, 8))
    wrinkles += gaussian_filter(random.normal(size=x.shape), (7, 1.4))
    height = wrinkles * (0.35 + 5 * edge)
    dy, dx = np.gradient(height)
    normals = np.stack([-dx, dy, np.ones_like(dx)], axis=-1)
    normals /= np.linalg.norm(normals, axis=-1, keepdims=True)
    image = Image.new("RGB", (576, 640), "#b4babf")
    pen = ImageDraw.Draw(image)
    ink = "#26292c"
    pen.text((96, 232), "PHC-01", ink, ImageFont.load_default(46))
    pen.line((98, 293, 470, 293), ink, 3)
    pen.text((96, 308), "Li-Po    3.7 V    1S", ink, ImageFont.load_default(32))
    pen.text((96, 361), "PROTECTED    /    10k NTC", ink, ImageFont.load_default(20))
    return dict(
        baseColorTexture=image,
        normalTexture=Image.fromarray(np.rint(127.5 * (1 + normals)).astype("uint8")),
    )


def battery(scene):
    # Illustrative protected pouch. The quoted envelope includes the seals,
    # folded margins and the insulated protection board at the lead exit.
    add(
        scene,
        "battery_cell",
        [body(33.775, 25, 2.35, 30.55, 35.5, 4, 1.85, 1.45)],
        "ffffff",
        0.39,
        0.67,
        **foil(),
    )
    seals = []
    for y in (7.32, 42.68):
        seals.append(body(34.8, y, 4.16, 31.7, 1.64, 0.32, 0.67, 0.12))
        for offset in (-0.42, -0.14, 0.14, 0.42):
            seals.append(body(34.8, y + offset, 4.45, 30.45, 0.13, 0.085, 0.055))
    add(scene, "battery_cell_seals", seals, "c9cacf", 0.31, 0.8)
    header = body(50.38, 25, 2.56, 4.24, 35.9, 3.58, 1.15, 0.62)
    add(
        scene,
        "battery_cell_header",
        [header.cut(body(52.3, 26, 3.48, 1.4, 4.3, 1.66, 0.2))],
        "c07915",
        0.31,
        0.24,
    )
    add(
        scene,
        "battery_cell_tape",
        [
            body(48.28, 25, 2.35, 2.65, 35.5, 4, 1.16, 1.04),
            *[body(50.55, y, 2.5, 3.88, 2.4, 3.7, 0.84, 0.66) for y in (9.55, 40.45)],
        ],
        "f5ab26",
        0.27,
        0.24,
    )
    add(
        scene,
        "battery_cell_insulator",
        [body(51.93, 26, 3.58, 1.12, 4.1, 1.46, 0.29, 0.18)],
        "282628",
        0.54,
    )


def speaker(scene):
    # PUI AS01208MS. The moving face points down through the tray slots.
    shell = body(66.6, 41, 1.65, 12, 5.5, 2.18, 0.45, 0.12)
    shell = shell.cut(body(66.6, 41, 1.4, 9.96, 3.6, 0.98, 1))
    add(scene, "battery_speaker", [shell], "29292d", 0.54)
    add(
        scene,
        "battery_speaker_surround",
        [body(66.6, 41, 1.78, 9.93, 3.57, 0.68, 0.98, 0.32)],
        "111115",
        0.32,
    )
    add(
        scene,
        "battery_speaker_diaphragm",
        [body(66.6, 41, 1.74, 8.76, 2.46, 0.52, 0.94, 0.25)],
        "595a60",
        0.3,
        0.35,
    )
    # The back plate steps in at all four corners to clear the wire lands.
    plate = body(66.6, 41, 3.8, 9.44, 5.5, 0.85, 0.24)
    for x in (61.88, 71.32):
        for y in (38.25, 43.75):
            plate = plate.cut(body(x, y, 3.6, 1.5, 2.72, 1.3, 0.18))
    # A brushed back with subdued illustrative pad and impedance markings.
    grain = np.random.default_rng(8).normal(size=(240, 416))
    brushed = np.clip(201 + 32 * gaussian_filter(grain, (0.32, 5)), 0, 255)
    stamp = Image.fromarray(brushed.astype("uint8")).convert("RGB")
    pen = ImageDraw.Draw(stamp)
    for x, symbol in [(69, "-"), (347, "+")]:
        pen.text((x, 38), symbol, "#505050", ImageFont.load_default(32), anchor="mm")
    pen.text((208, 120), "8 OHM", "#666666", ImageFont.load_default(23), anchor="mm")
    add(
        scene,
        "battery_speaker_plate",
        [plate.edges("not |Z").fillet(0.065)],
        "dbdfe3",
        0.4,
        0.81,
        baseColorTexture=stamp,
    )
    add(
        scene,
        "battery_speaker_lip",
        [body(x, 41, 3.8, 0.7, 2.68, 0.42, 0.13, 0.08) for x in (61.38, 71.82)],
        "47464b",
        0.38,
    )
    add(
        scene,
        "battery_speaker_contacts",
        [body(x, 43.01, 3.81, 1.13, 1.31, 0.19, 0.12, 0.05) for x in (61.88, 71.32)],
        "e2b461",
        0.28,
        0.76,
    )
    joints = []
    for x in (61.88, 71.32):
        joint = tm.creation.icosphere(subdivisions=2)
        joint.apply_scale([0.49, 0.56, 0.36])
        joints.append(joint.apply_translation([x, 43.03, 4.04]))
    add(scene, "battery_speaker_solder", joints, "c0c3c3", 0.25, 0.87)


def actuator(scene):
    # C08-005 can. Revolve the stamped shoulder, seam and rolled top edge.
    profile = [
        (0, 1.35),
        (3.66, 1.35),
        (3.8, 1.37),
        (3.94, 1.47),
        (4, 1.62),
        (4, 4.18),
        (3.98, 4.26),
        (3.9, 4.31),
        (3.83, 4.32),
        (3.83, 4.4),
        (3.92, 4.43),
        (3.93, 4.5),
        (3.87, 4.59),
        (3.72, 4.65),
        (3.59, 4.65),
        (3.5, 4.6),
        (3.45, 4.48),
        (0, 4.48),
    ]
    can = tm.creation.revolve(profile, sections=80).apply_translation([65.5, 26.4, 0])
    add(scene, "tray_LRA", [can], "c8caca", 0.27, 0.87)
    film = Image.new("RGB", (256, 256), "#ccced0")
    pen = ImageDraw.Draw(film)
    pen.text((128, 111), "C08-005", "#43454a", ImageFont.load_default(28), anchor="mm")
    pen.text((128, 147), "LRA", "#43454a", ImageFont.load_default(19), anchor="mm")
    disk = tm.creation.cylinder(radius=3.38, height=0.055, sections=80)
    add(
        scene,
        "tray_LRA_film",
        [disk.apply_translation([65.5, 26.4, 4.51])],
        "ffffff",
        0.46,
        0.32,
        baseColorTexture=film,
    )
    # The flexible lead tab exits through the break in the locating ring.
    tab = body(61.53, 26.4, 1.55, 4.04, 2.74, 0.24, 1.12, 0.09)
    boot = body(60.55, 26.4, 1.75, 1.72, 2.15, 0.73, 0.62, 0.33)
    for shape, name, color in [(tab, "tab", "a36120"), (boot, "boot", "34353b")]:
        part = shape.rotate((65.5, 26.4, 0), (65.5, 26.4, 1), 41)
        add(scene, "tray_LRA_" + name, [part], color, 0.4)


def add_accessories(scene):
    battery(scene)
    speaker(scene)
    actuator(scene)
