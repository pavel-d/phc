"""Add presentation finishes to the assembly without changing manufacturing solids."""

from io import BytesIO
from pathlib import Path
import subprocess
import cadquery as cq
import numpy as np
from PIL import Image
import trimesh as tm
from scipy.ndimage import gaussian_filter
from trimesh.visual import TextureVisuals
from trimesh.visual.material import PBRMaterial
from accessories import add_accessories


def rounded_parts():
    # Optical edge breaks in the viewing mesh only, dimensions in millimetres.
    assembly = cq.Assembly.load("mechanical/PHC.step")
    for key, radius in {
        "bezel": 0.125,
        "tray": 0.065,
        "action": 0.105,
        "plus": 0.06,
        "minus": 0.06,
        "M1_6_1": 0.085,
        "glass": 0.12,
    }.items():
        solid = assembly.objects[key].toCompound().Solids()[0]
        # Roll the visible rim and chamfers only. The flat reliefs on the
        # underside of the bezel are clearance surfaces for the lens.
        edges = solid.Edges()
        if key == "bezel":
            edges = [edge for edge in edges if edge.BoundingBox().zmin > 13.34]
        shape = solid.fillet(radius, edges)
        if not shape.isValid():
            raise ValueError(key)
        verts, faces = shape.tessellate(0.014, 0.36)
        m = tm.Trimesh([v.toTuple() for v in verts], faces)
        m.update_faces(m.nondegenerate_faces())
        m.remove_unreferenced_vertices()
        if not m.is_volume:
            raise ValueError("Invalid rounded mesh " + key)
        yield key, m


def thread():
    # A swept triangular crest with a short runout below the head.
    t = np.linspace(0, 27, 27 * 28 + 1)
    phase = t * 2 * np.pi
    r = 0.611 + 0.189 * np.minimum(1, np.minimum(t, t[-1] - t) * 2)
    rad = np.column_stack([np.full_like(r, 0.605), r, np.full_like(r, 0.605)])
    v = np.stack(
        [
            rad * np.cos(phase[:, None]),
            rad * np.sin(phase[:, None]),
            2.995 + 0.35 * t[:, None] + np.array([-0.14, 0, 0.14]),
        ],
        axis=-1,
    )
    j = np.arange(len(t) - 1)[:, None] * 3 + np.array([0, 1])
    faces = np.stack([j, j + 3, j + 4, j, j + 4, j + 1], axis=-1).reshape(-1, 3)
    return tm.Trimesh(v.reshape(-1, 3), faces, process=False)


def polymer():
    # Tileable height field at two spatial scales, 12 mm per repeat.
    noise = np.random.default_rng(7102).standard_normal((192, 192))
    height = gaussian_filter(noise, 0.53, mode="wrap") + 0.56 * gaussian_filter(
        noise, 2, mode="wrap"
    )
    slopes = np.stack(
        [
            (np.roll(height, 1, axis=i) - np.roll(height, -1, axis=i)) * 0.19
            for i in (1, 0)
        ]
        + [np.ones_like(height)],
        axis=-1,
    )
    slopes /= np.linalg.norm(slopes, axis=-1, keepdims=True)
    normal = Image.fromarray(np.rint(127.5 * (1 + slopes)).astype("uint8"))
    grain = np.clip(221 + height * 24, 0, 255).astype("uint8")
    return dict(
        normalTexture=normal,
        baseColorTexture=Image.fromarray(np.repeat(grain[:, :, None], 3, axis=2)),
    )


def frost():
    y, x = np.mgrid[1:-1:256j, -1:1:160j]
    light = 0.62 + 0.32 * np.exp(-1.7 * (x * x + (y + 0.46) ** 2))
    light += 0.26 * np.exp(-(((np.maximum(abs(x), abs(y)) - 0.94) * 21) ** 2))
    light *= 1 - 0.83 * np.clip(
        (0.049 - abs(abs(x) + abs(y) * 9 / 5.42 - 0.42)) / 0.014, 0, 1
    )
    return Image.fromarray(
        np.repeat(np.clip(light[:, :, None] * 255, 0, 255).astype("uint8"), 3, axis=2)
    )


def finish(source):
    rounded = dict(rounded_parts())
    helix = thread()
    frame = Image.open(
        BytesIO(subprocess.check_output(["node", "tools/poster.cjs"]))
    ).convert("RGB")
    matte = polymer()
    out = tm.Scene()
    add_accessories(out)
    for name in source.graph.nodes_geometry:
        if name in {"battery_cell", "battery_speaker", "tray_LRA"}:
            continue
        transform, part = source.graph[name]
        raw = source.geometry[part]
        color = raw.visual.vertex_colors.copy()
        mesh = rounded.get(part, raw).copy()
        mesh.apply_transform(transform)
        mat = "Moulded package"
        roughness, metal = 0.58, 0.05
        tint = None
        textures = {}
        uv = None
        if name.startswith("screws_"):
            mesh = rounded["M1_6_1"].copy()
            x, y = raw.bounds.mean(axis=0)[:2]
            mesh.apply_translation([x - 4.25, y - 4.25, 0])
            shaft = mesh.vertices[:, 2] < 12.74
            mesh.vertices[shaft, :2] = [x, y] + (
                mesh.vertices[shaft, :2] - [x, y]
            ) * 0.765
            mesh = tm.util.concatenate(
                (mesh, helix.copy().apply_translation([x, y, 0]))
            )
            mesh.apply_transform(
                tm.transformations.rotation_matrix(
                    0.59 * int(name[-1]), [0, 0, 1], [x, y, 0]
                )
            )
            mat, roughness, metal, tint = "Black oxide steel", 0.29, 0.86, "646567"
        if part in rounded or name.startswith("screws_"):
            mesh = tm.graph.smooth_shade(mesh, angle=np.radians(36), facet_minarea=None)
            _ = mesh.vertex_normals
        x, y, z = mesh.vertices.T
        if name in {"bezel_bezel", "tray_tray", "cap_plus", "cap_minus", "cap_sleep"}:
            mat, roughness, metal = "Microtextured charcoal", 0.52, 0.12
            tint = (
                "37393c"
                if part == "bezel"
                else "2b2d31"
                if part == "tray"
                else "484b50"
            )
            textures = matte
            uv = np.column_stack((x + 0.77 * z, y + 0.83 * z)) / 12
        elif name in {"glass_active", "glass_glass"}:
            # One optical finish across the lit matrix and the passive mask.
            mat, roughness, metal, tint = "Smoked cover glass", 0.12, 0, "050709"
            if name == "glass_active":
                mat = "AMOLED"
                uv = np.column_stack(((x - 37.13) / 48.96, (y - 26) / 36.72)) + 0.5
                textures = dict(emissiveFactor=[1.0, 1.0, 1.0], emissiveTexture=frame)
        elif name == "cap_action":
            mat, roughness, tint = "Frosted optical resin", 0.36, "543c25"
            uv = np.clip(
                np.column_stack(((x - 72.5) / 5.42, (y - 26) / 9)) + 0.5, 0.002, 0.998
            )
            textures = dict(emissiveFactor=[1.0, 0.29, 0.016], emissiveTexture=frost())
        elif name.startswith(("wire_plug", "pcb_J", "pcb_TP", "pcb_Y", "battery_tips")):
            mat, roughness, metal = "Plated metal", 0.28, 0.81
        elif name.startswith("wire_"):
            mat, roughness, metal = "Cable jacket", 0.64, 0
            # Copying and transforming the input clears trimesh's normal cache.
            _ = mesh.vertex_normals
        elif name in {"tray_GNSS", "tray_WLAN", "tray_ISM", "glass_tail"}:
            mat, roughness, metal = "Copper flex", 0.42, 0.56
        elif name.startswith(("pcb_carrier", "pcb_tracks")):
            mat, roughness, metal = "Green solder mask", 0.39, 0.16
        if tint:
            color = np.tile([*bytes.fromhex(tint), 255], (len(mesh.vertices), 1))
        rgb = color[:, :3] / 255
        linear = np.where(rgb < 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
        if name in {"tray_tray", "bezel_bezel"}:
            linear[abs(z - 9.75) < 0.03] *= 0.28
        if name.startswith("screws_"):
            linear[
                (z > 13.3)
                & (z < 13.5)
                & (
                    np.hypot(
                        x - np.mean(raw.bounds[:, 0]), y - np.mean(raw.bounds[:, 1])
                    )
                    < 1.1
                )
            ] *= 0.18
        color[:, :3] = np.rint(255 * linear).astype("uint8")
        material = PBRMaterial(
            name=mat, roughnessFactor=roughness, metallicFactor=metal, **textures
        )
        mesh.visual = TextureVisuals(uv=uv, material=material)
        mesh.visual.vertex_attributes["color"] = color
        out.add_geometry(mesh, geom_name=part, node_name=name)

    def scale(tree):
        scene = tree["scenes"][tree["scene"]]
        tree["nodes"].append(
            {"name": "PHC", "scale": [0.001] * 3, "children": scene["nodes"]}
        )
        scene["nodes"] = [len(tree["nodes"]) - 1]

    return tm.exchange.gltf.export_glb(out, tree_postprocessor=scale)


if __name__ == "__main__":
    import sys

    Path(sys.argv[2]).write_bytes(finish(tm.load_scene(sys.argv[1])))
