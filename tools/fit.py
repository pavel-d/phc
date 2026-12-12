"""Cross-check the saved STEP files, using the actual KiCad component placements."""

from pathlib import Path
import json
import cadquery as cq

# KiCad reuses part names, so load its shape tree without deduplicating names.
pcb = list(cq.importers.importStep("hardware/PHC-board.step").val())
assembly = cq.Assembly.load("mechanical/PHC.step")
assert len(pcb) == 199
substrate = max(pcb, key=lambda s: s.BoundingBox().xlen)
datum = assembly.objects["carrier"].toCompound().BoundingBox().center.z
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
report = dict(board_and_parts=len(pcb), checked_against=list(items), intersections=hits)
print(report)
Path("checks/board-fit.json").write_text(json.dumps(report, indent=2) + "\n")
assert not hits
