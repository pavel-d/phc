"""Read back KiCad RF copper and test the L2 ground projection."""

from collections import defaultdict
import json
from pathlib import Path
import numpy as np
from board import RF_SIGNALS, PAIR_SIGNALS
from stackup import RF_WIDTH, PAIR_WIDTH
from release import fields, field, hardware, loads, require


def plane_polygons(pcb):
    for zone in fields(pcb, "zone"):
        if not fields(zone, "net") or field(zone, "net") != "GND":
            continue
        for fill in fields(zone, "filled_polygon"):
            if field(fill, "layer") != "In1.Cu":
                continue
            points = np.array([p[1:3] for p in fields(fields(fill, "pts")[0], "xy")])
            yield points, np.roll(points, -1, axis=0)


def coverage(samples, polygons):
    # KiCad bridges cutouts into a polygon. Even-odd crossing cancels doubled edges.
    x, y = np.array(samples).T
    covered = np.zeros(len(x), bool)
    for start, end in polygons:
        near = (
            ((start[:, 1] > min(y)) | (end[:, 1] > min(y)))
            & ((start[:, 1] <= max(y)) | (end[:, 1] <= max(y)))
            & (start[:, 1] != end[:, 1])
        )
        a, b = start[near].T
        d, e = end[near].T
        inside = np.zeros(len(x), bool)
        for row in np.unique(y):
            edges = (b > row) != (e > row)
            hits = np.sort(
                a[edges]
                + (row - b[edges]) * (d[edges] - a[edges]) / (e[edges] - b[edges])
            )
            inside[y == row] = np.searchsorted(hits, x[y == row]) % 2 == 1
        covered |= inside
    return covered


def audit():
    pcb = loads((hardware / "PHC.kicad_pcb").read_text())
    vias = fields(pcb, "via")
    require(not any(field(v, "net") in RF_SIGNALS for v in vias), "RF via")
    ground = np.array(
        [fields(v, "at")[0][1:3] for v in vias if field(v, "net") == "GND"]
    )
    polygons = list(plane_polygons(pcb))
    require(polygons, "Missing L2 ground fill")
    paths = defaultdict(list)
    for seg in fields(pcb, "segment"):
        net = field(seg, "net")
        if net in PAIR_SIGNALS and field(seg, "layer") in ("F.Cu", "B.Cu"):
            require(field(seg, "width") == PAIR_WIDTH, net + " changed outer width")
        if net not in RF_SIGNALS:
            continue
        require(
            field(seg, "layer") == "F.Cu" and field(seg, "width") == RF_WIDTH,
            net + " changed RF geometry",
        )
        paths[net].append(np.array([fields(seg, k)[0][1:3] for k in ("start", "end")]))
    require(paths.keys() == RF_SIGNALS, "Missing RF net")
    report = {}
    for net, segs in sorted(paths.items()):
        samples = []
        length = 0
        branches = defaultdict(list)
        for a, b in segs:
            d = b - a
            size = np.linalg.norm(d)
            length += size
            branches[tuple(a)].append(d / size)
            branches[tuple(b)].append(-d / size)
            n = int(np.ceil(size / 0.025))
            p = a + (np.arange(n)[:, None] + 0.5) / n * d
            samples.extend(p)
        sharp = [
            (np.array(k) - [60, 50]).round(4).tolist()
            for k, v in branches.items()
            if len(v) == 2 and v[0] @ v[1] > -0.7
        ]
        samples = np.array(samples)
        good = coverage(samples, polygons)
        missing = samples[~good] - [60, 50]
        distances = np.linalg.norm(samples[:, None] - ground, axis=2).min(axis=1)
        report[net] = dict(
            length_mm=round(float(length), 4),
            segments=len(segs),
            samples=len(samples),
            uncovered=len(missing),
            first_uncovered_xy_mm=missing[0].round(4).tolist()
            if len(missing)
            else None,
            turns_over_45_deg_xy_mm=sharp,
            max_distance_to_nearest_ground_via_mm=round(float(max(distances)), 3),
        )
    Path("checks/rf.json").write_text(json.dumps(report, indent=2) + "\n")
    print(
        {
            k: (
                v["uncovered"],
                v["turns_over_45_deg_xy_mm"],
                v["max_distance_to_nearest_ground_via_mm"],
            )
            for k, v in report.items()
        }
    )
    print(sum(x["samples"] for x in report.values()), "samples")


if __name__ == "__main__":
    audit()
