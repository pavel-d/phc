"""Audit Rev C, derive build tables, then package the project from its root."""

import csv
import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from sexpdata import loads
from stackup import COPPER, DIELECTRICS, STACK, THICKNESS

hardware = Path("hardware")
checks = Path("checks")
mechanical = Path("mechanical")


def rows(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def write(path, header, contents):
    with path.open("w", newline="") as stream:
        out = csv.writer(stream, lineterminator="\n")
        out.writerow(header.split())
        out.writerows(contents)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def group_parts():
    parts = rows(hardware / "parts.csv")
    placements = rows(hardware / "placements.csv")
    refs = {p["Ref"]: p for p in parts}
    require(
        len(refs) == len(parts) == 219, "Unexpected or duplicate component reference"
    )
    require(
        Counter(p["Ref"] for p in placements) == Counter(set(refs) - {"C95"}),
        "Position export does not match design",
    )
    groups = defaultdict(list)
    placed = []
    for ref, p in refs.items():
        status = (
            "DNP"
            if ref == "C95"
            else "Copper only"
            if p["Footprint"] in ("Probe", "Wire2", "Wire3")
            else "Place"
        )
        groups[status, p["Value"], p["Footprint"]].append(ref)
    for position in placements:
        ref = position["Ref"]
        p = refs[ref]
        require(
            p["Footprint"] == position["Package"] and p["Value"] == position["Val"],
            ref + " package or value",
        )
        require(
            position["Side"] == {"F": "top", "B": "bottom"}[p["Side"]], ref + " side"
        )
        require(
            math.isclose(float(position["PosX"]), float(p["X_mm"]), abs_tol=1e-5)
            and math.isclose(float(position["PosY"]), -float(p["Y_mm"]), abs_tol=1e-5)
            and (float(position["Rot"]) - float(p["Angle"])) % 360 == 0,
            ref + " position",
        )
        if p["Footprint"] not in ("Probe", "Wire2", "Wire3"):
            placed.append(position.values())
    require(len(placed) == 198, "Unexpected number of mounted parts")
    write(hardware / "assembly.csv", " ".join(placements[0]), placed)
    write(
        hardware / "bom.csv",
        "Action Qty Value Footprint References",
        [
            (status, len(group), value, fp, " ".join(group))
            for (status, value, fp), group in sorted(groups.items())
        ],
    )

    def part_keys(table):
        return Counter(
            (r["References"], r["Qty"], r["Value"], r["Footprint"]) for r in table
        )

    sources = rows(hardware / "sourcing.csv")
    require(
        part_keys(sources)
        == part_keys(p for p in rows(hardware / "bom.csv") if p["Action"] == "Place"),
        "Sourcing table out of sync with BOM",
    )
    require(
        all(p["Source"].startswith("https://") and p["Candidate_MPN"] for p in sources),
        "Missing candidate source",
    )
    print(Counter(p["Status"] for p in sources))
    print(len(refs), "references,", len(placed), "mounted components")


def shopping_list():
    extras = rows(mechanical / "accessories.csv")
    require(
        Counter(p["Interface"] for p in extras if p["Group"] == "Accessory")
        == Counter("J1 J2 J3 J4 J5 J8 J9".split()),
        "Off-board interface mismatch",
    )
    require(
        {p["Interface"] for p in extras if p["Group"] == "Print"}
        == {p.name for p in mechanical.glob("*.stl")},
        "Print list mismatch",
    )
    lines = []
    for p in extras:
        require(int(p["Qty"]) > 0 and p["Source"].startswith("https://"), p["Item"])
        lines.append(
            [
                p["Group"],
                p["Qty"],
                p["Interface"],
                p["Item"],
                p["Target"],
                p["Status"],
                p["Source"],
                "",
                p["Qualification"],
            ]
        )
    for p in rows(hardware / "sourcing.csv"):
        lines.append(
            [
                "PCB",
                p["Qty"],
                p["References"],
                p["Value"] + " / " + p["Footprint"],
                p["Manufacturer"] + " " + p["Candidate_MPN"],
                p["Status"],
                p["Source"],
                p["Alternate"],
                p["Review"],
            ]
        )
    write(
        hardware / "shopping-list.csv",
        "Group Qty Reference Item Specification Status Source Alternate Review",
        lines,
    )


def storage_variants():
    standard, larger = rows(hardware / "storage.csv")
    for option in (standard, larger):
        size = math.prod(
            int(option[k]) for k in ("Blocks", "Pages_per_block", "Bytes_per_page")
        )
        require(
            size == int(option["Raw_MiB"]) * 2**20 and option["Ref"] == "U15",
            "Storage geometry",
        )
    for table, reference, value in (
        ("assembly", "Ref", "Val"),
        ("bom", "References", "Value"),
    ):
        records = rows(hardware / (table + ".csv"))
        (chip,) = [r for r in records if r[reference] == "U15"]
        require(chip[value] == standard["MPN"], "Default NAND mismatch")
        chip[value] = larger["MPN"]
        write(
            hardware / (table + "-1GB.csv"),
            " ".join(records[0]),
            [r.values() for r in records],
        )


def fields(obj, name):
    return [item for item in obj if isinstance(item, list) and str(item[0]) == name]


def field(obj, name):
    (item,) = fields(obj, name)
    return item[1]


def check_interfaces(pcb):
    expected = {
        "LR_CS": {"U1.7", "U6.24", "R16.1"},
        "LR_MOSI": {"U1.8", "U6.22"},
        "LR_MISO": {"U1.11", "U6.21"},
        "LR_SCK": {"U1.10", "U6.23"},
        "NAND_CS": {"U1.104", "U15.1", "R39.1"},
        "NAND_MOSI": {"U1.2", "U15.5"},
        "NAND_MISO": {"U1.3", "U15.2"},
        "NAND_SCK": {"U1.90", "U15.6"},
        "NAND_CTRL": {"R40.1", "U15.3", "U15.7"},
        "UP": {"SW1.1", "R19.1", "U16.1"},
        "DOWN": {"SW2.1", "R20.1", "U16.2"},
        "CARD_DET": {"J6.9", "R32.1", "U16.3"},
    }
    actual = defaultdict(set)
    for fp in fields(pcb, "footprint"):
        (ref,) = [prop[2] for prop in fields(fp, "property") if prop[1] == "Reference"]
        for pad in fields(fp, "pad"):
            if fields(pad, "net"):
                actual[field(pad, "net")].add(f"{ref}.{pad[1]}")
    for name, endpoints in expected.items():
        require(actual[name] == endpoints, f"{name} endpoints changed: {actual[name]}")
    require(
        {"U16.6", "U1.22"} <= actual["SCL"] and {"U16.7", "U1.23"} <= actual["SDA"],
        "Input expander I2C",
    )


def check_stack(pcb):
    (general,) = fields(pcb, "general")
    (setup,) = fields(pcb, "setup")
    (stack,) = fields(setup, "stackup")
    layers = fields(stack, "layer")
    copper = tuple(field(l, "thickness") for l in layers if l[1].endswith(".Cu"))
    dielectrics = tuple(
        (field(l, "material"), field(l, "thickness"), field(l, "epsilon_r"))
        for l in layers
        if l[1].startswith("dielectric ")
    )
    require(
        field(general, "thickness") == THICKNESS and copper == COPPER,
        STACK + " thickness or copper mismatch",
    )
    require(
        dielectrics == tuple(("FR4 " + m, t, k) for m, t, k in DIELECTRICS),
        STACK + " dielectrics mismatch",
    )
    job = json.loads((hardware / "engineering-sample" / "PHC-job.gbrjob").read_text())
    require(
        job["GeneralSpecs"]["BoardThickness"] == THICKNESS,
        "Gerber job thickness mismatch",
    )


def routing():
    pcb = loads((hardware / "PHC.kicad_pcb").read_text())
    check_stack(pcb)
    check_interfaces(pcb)
    lengths = Counter()
    via_counts = Counter()
    widths = defaultdict(set)
    layers = defaultdict(set)
    segments = fields(pcb, "segment")
    vias = fields(pcb, "via")
    for s in segments:
        name = field(s, "net")
        lengths[name] += math.dist(fields(s, "start")[0][1:3], fields(s, "end")[0][1:3])
        widths[name].add(field(s, "width"))
        layers[name].add(field(s, "layer"))
    for v in vias:
        require(
            (field(v, "size"), field(v, "drill")) == (0.35, 0.20),
            "Via geometry differs from the fabrication instructions",
        )
        require(
            str(field(v, "capping")) == str(field(v, "filling")) == "yes",
            "Unfilled or uncapped via",
        )
        via_counts[field(v, "net")] += 1
    pins = Counter(
        field(p, "net")
        for fp in fields(pcb, "footprint")
        for p in fields(fp, "pad")
        if fields(p, "net")
    )
    nc = {n for n in pins if n.startswith("unconnected-")}
    require(all(pins[n] == 1 for n in nc), "Repeated no-connect")
    nets = set(pins) - nc
    require(nets == set(lengths) | set(via_counts), "Unaccounted copper net")
    write(
        checks / "routing.csv",
        "Net Pads Planar_sum_mm Vias Widths_mm Track_layers",
        [
            (
                n,
                pins[n],
                f"{lengths[n]:.3f}",
                via_counts[n],
                " ".join(map(str, sorted(widths[n]))),
                " ".join(sorted(layers[n])),
            )
            for n in sorted(nets)
        ],
    )
    print(
        len(nets),
        "routed nets,",
        len(nc),
        "no-connects,",
        len(segments),
        "segments,",
        len(vias),
        "filled and capped vias",
    )


def prepare_stencil():
    # KiCad plots paste on DNP footprints. Leave C95 available for hand tuning.
    stencil = hardware / "engineering-sample" / "PHC-F_Paste.gtp"
    data = stencil.read_bytes()
    filtered, removed = re.subn(
        rb"%TO\.C,C95\*%\n(?:X-?\d+Y-?\d+D03\*\n){2}%TD\*%\n", b"", data
    )
    require(removed <= 1 and b"%TO.C,C95*%" not in filtered, "Unexpected C95 paste")
    mic = filtered.split(b"%TO.C,MK1*%")
    require(
        len(mic) == 2 and mic[1].split(b"%TD*%")[0].count(b"G36*") == 9,
        "Missing microphone stencil apertures",
    )
    if removed:
        stencil.write_bytes(filtered)


def verify():
    for report in ("board", "parity"):
        contents = (checks / (report + ".txt")).read_text()
        for metric in ("DRC violations", "unconnected pads", "Footprint errors"):
            require("Found 0 " + metric in contents, report + " " + metric)
    require("Errors 0  Warnings 0" in (checks / "electrical.txt").read_text(), "ERC")
    require(
        len(list((hardware / "engineering-sample").glob("PHC-*"))) == 16,
        "Missing plots",
    )
    fit = json.loads((checks / "board-fit.json").read_text())
    require(
        fit["board_and_parts"] == 199 and not fit["intersections"],
        "STEP assembly collision or missing parts",
    )
    report = json.loads((checks / "mechanical.json").read_text())
    require(not report.pop("intersections_mm3"), "Envelope collision")
    require(
        len(report) == 6 and all(item["watertight"] for item in report.values()),
        "Print meshes",
    )
    require(
        fit.get("max_body_mm")
        == {"speaker": [12.1, 5.6, 3.1], "LRA": [8.1, 8.1, 3.45]},
        "Recheck accessory fit",
    )
    prepare_stencil()
    with ZipFile(hardware / "PHC-fab-review.zip", "w", ZIP_DEFLATED) as out:
        for path in sorted((hardware / "engineering-sample").glob("PHC-*")):
            out.write(path, path.name)
    with ZipFile(mechanical / "print.zip", "w", ZIP_DEFLATED) as out:
        for name in sorted(report):
            filename = name + ".stl"
            out.write(mechanical / filename, filename)
    for f in [
        "mechanical/print.zip",
        "mechanical/PHC.step",
        "mechanical/PHC.glb",
        "hardware/PHC.pdf",
        "hardware/PHC-board.step",
        "site/PHC.html",
        "tools/BUILD.md",
        "checks/rf.json",
        "checks/impedance.json",
        "checks/wifi.json",
        "hardware/RF.md",
    ]:
        require(Path(f).stat().st_size > 100, f)


def package():
    output = Path("PHC-01.zip")
    archive_link = r'<a href="\.\./PHC-01\.zip" download>Project archive ↘</a\s*>'
    files = [Path("README.md"), Path(".gitignore"), Path("PHC-demo.html")]
    for directory in ("hardware", "mechanical", "checks", "site", "tools"):
        for p in Path(directory).rglob("*"):
            if (
                p.is_symlink()
                or p.is_relative_to(hardware / "quotes")
                or not p.is_file()
                or any(
                    part.startswith(".")
                    or part in ("__pycache__", "node_modules")
                    or part.endswith("-backups")
                    for part in p.parts
                )
            ):
                continue
            if p.suffix not in (".kicad_prl", ".lck", ".pyc"):
                files.append(p)
    with ZipFile(output, "w", ZIP_DEFLATED, compresslevel=9) as out:
        for p in sorted(files):
            if p.suffix == ".html" and p.parent == Path("site"):
                html, n = re.subn(archive_link, "", p.read_text())
                require(n == 1, "Project link changed")
                out.writestr("phc/" + str(p), html)
            else:
                out.write(p, "phc/" + str(p))
    with ZipFile(output) as archive:
        require(archive.testzip() is None, "Archive CRC failure")
        print(
            len(archive.namelist()),
            "files,",
            output.stat().st_size,
            "bytes, sha256",
            hashlib.sha256(output.read_bytes()).hexdigest(),
        )


if __name__ == "__main__":
    verify()
    group_parts()
    shopping_list()
    storage_variants()
    routing()
    package()
