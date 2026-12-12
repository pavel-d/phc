"""Cross-check the saved STEP files, using the actual KiCad component placements."""

from pathlib import Path
import json
import cadquery as cq
import numpy as np
import trimesh
from stackup import THICKNESS


def inspect_window(assembly):
    """Measure the face-down print, independently of the case generator."""
    bezel = trimesh.load_mesh("mechanical/bezel.stl")
    assert bezel.is_volume and bezel.body_count == 1

    def opening(depth):
        cut = bezel.section(plane_origin=[0, 0, depth], plane_normal=[0, 0, 1])
        # Only the display spans more than half the shell inside the perimeter.
        (window,) = [
            loop[:, :2] for loop in cut.discrete if 39 < np.ptp(loop[:, 0]) < 70
        ]
        return np.array([window.min(axis=0), window.max(axis=0)])

    # The first 0.65 mm is a 45-degree lead-in. Sample just inside the face
    # to avoid a coincident plane through the first layer of triangles.
    face = opening(0.01) + np.array([[-0.01, -0.01], [0.01, 0.01]])
    throat = opening(0.90)
    np.testing.assert_allclose(face, [[7.25, 4.09], [67.91, 47.91]], atol=0.002)
    np.testing.assert_allclose(throat, [[7.9, 4.74], [67.26, 47.26]], atol=0.002)
    lens = assembly.objects["glass"].toCompound().BoundingBox()
    display = assembly.objects["active"].toCompound().BoundingBox()
    np.testing.assert_allclose([display.xlen, display.ylen], [48.96, 36.72], atol=0.001)
    overlap = np.abs(throat - [[lens.xmin, lens.ymin], [lens.xmax, lens.ymax]])
    np.testing.assert_allclose(overlap, 1.10, atol=0.001)
    gap = (
        assembly.objects["bezel"]
        .toCompound()
        .distance(assembly.objects["glass"].toCompound())
    )
    assert abs(gap - 0.10) < 0.001
    return {
        "face_opening_mm": (face[1] - face[0]).round(3).tolist(),
        "inner_opening_mm": (throat[1] - throat[0]).round(3).tolist(),
        "adhesive_land_mm": round(float(overlap.min()), 3),
        "lens_gap_mm": round(gap, 3),
        "active_area_mm": [round(display.xlen, 3), round(display.ylen, 3)],
    }


# KiCad reuses part names, so load its shape tree without deduplicating names.
pcb = list(cq.importers.importStep("hardware/PHC-board.step").val())
assembly = cq.Assembly.load("mechanical/PHC.step")
assert len(pcb) == 199
substrate = max(pcb, key=lambda s: s.BoundingBox().xlen)
datum = assembly.objects["carrier"].toCompound().BoundingBox().center.z
assert (
    abs(assembly.objects["carrier"].toCompound().BoundingBox().zlen - THICKNESS) < 0.001
)
offset = datum + substrate.BoundingBox().center.z
items = {
    name: assembly.objects[name].toCompound()
    for name in (
        "tray",
        "bezel",
        "cell",
        "glass",
        "COF",
        "tail",
        "speaker",
        "grilleTape",
        "baffle",
        "speakerSeal",
        "cellTape",
        "motorTape",
        "lensTape",
        "LRA",
        "action",
        "plus",
        "minus",
        "sleep",
        "ISM",
        "GNSS",
        "WLAN",
    )
}
# Substitute the tolerance maxima, retaining the STEP seating planes and centres.
limits = {"speaker": (12.1, 5.6, 3.1), "LRA": (8.1, 8.1, 3.45)}
for name, (w, h, t) in limits.items():
    b = items[name].BoundingBox()
    plane = cq.Workplane("XY", origin=(b.center.x, b.center.y, b.zmin))
    items[name] = (
        (plane.circle(w / 2) if name == "LRA" else plane.rect(w, h)).extrude(t).val()
    )
    for other, solid in items.items():
        if other != name:
            assert items[name].intersect(solid).Volume() < 0.00001, (name, other)
bounds = {k: v.BoundingBox() for k, v in items.items()}
hits = []
for index, part in enumerate(pcb):
    actual = part.rotate((0, 0, 0), (1, 0, 0), 180).translate((0, 0, offset))
    a = actual.BoundingBox()
    if part is substrate:
        assert abs(a.xlen - 74.8) < 0.001 and abs(a.ylen - 48.8) < 0.001
    for name, b in bounds.items():
        if any(
            min(getattr(a, d + "max"), getattr(b, d + "max"))
            - max(getattr(a, d + "min"), getattr(b, d + "min"))
            < 0.0001
            for d in "xyz"
        ):
            continue
        common = actual.intersect(items[name]).Volume()
        if common > 0.00001:
            hits.append(
                dict(
                    index=index,
                    near_mm=[round(v, 3) for v in a.center.toTuple()],
                    part=name,
                    volume_mm3=round(common, 5),
                )
            )
report = dict(
    board_and_parts=len(pcb),
    checked_against=list(items),
    intersections=hits,
    max_body_mm=limits,
    window=inspect_window(assembly),
)
print(report)
Path("checks/board-fit.json").write_text(json.dumps(report, indent=2) + "\n")
assert not hits
