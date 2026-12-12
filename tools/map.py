"""Build the St Albans vector layers from an Osmium GeoJSON export."""

from collections import defaultdict
from pathlib import Path
import json
import sys


def metres(point):
    lon, lat = point
    return [round((lon + 0.343) * 68918), round((51.748 - lat) * 111320)]


def layer(tags, polygon):
    if polygon:
        if "building" in tags:
            return "buildings"
        if tags.get("natural") == "water" or tags.get("waterway") == "riverbank":
            return "water"
        if tags.get("natural") in ("wood", "scrub") or tags.get("landuse") == "forest":
            return "woods"
        if tags.get("leisure") in (
            "park",
            "garden",
            "golf_course",
            "pitch",
            "common",
        ) or tags.get("landuse") in (
            "meadow",
            "grass",
            "recreation_ground",
            "farmland",
            "village_green",
        ):
            return "green"
        if tags.get("amenity") == "parking":
            return "parking"
        return None
    if tags.get("waterway") in ("river", "stream", "canal"):
        return "streams"
    road = tags.get("highway")
    if road in (
        "primary",
        "trunk",
        "secondary",
        "tertiary",
        "primary_link",
        "trunk_link",
    ):
        return "main"
    if road in ("residential", "living_street", "unclassified"):
        return "streets"
    if road in ("service", "pedestrian"):
        return "lanes"
    if road in ("track", "path", "footway", "bridleway", "cycleway", "steps"):
        return "paths"
    return None


def extract(source):
    layers = defaultdict(list)
    for feature in source["features"]:
        tags, geom = feature["properties"], feature["geometry"]
        if geom["type"] not in ("LineString", "MultiPolygon"):
            continue
        polygon = geom["type"] == "MultiPolygon"
        name = layer(tags, polygon)
        if not name:
            continue
        lines = (
            [poly[0] for poly in geom["coordinates"]]
            if polygon
            else [geom["coordinates"]]
        )
        for line in lines:
            points = []
            for coord in line:
                pt = metres(coord)
                if not points or pt != points[-1]:
                    points.append(pt)
            if len(points) < (4 if polygon else 2) or not any(
                abs(x) < 840 and abs(y) < 680 for x, y in points
            ):
                continue
            # Keep the first vertex absolute and store subsequent steps in metres.
            coords = points[0].copy()
            for (x, y), (px, py) in zip(points[1:], points):
                coords.extend((x - px, y - py))
            layers[name].append(coords)
    return layers


layers = extract(json.loads(Path(sys.argv[1]).read_text()))
Path("site/offline-map.js").write_text(
    "// © OpenStreetMap contributors, ODbL 1.0 — https://www.openstreetmap.org/copyright\n"
    "window.mapLayers = " + json.dumps(layers, separators=(",", ":")) + ";\n"
)
