# Rebuilding PHC–01

Use the project root, the directory containing `hardware`, `site` and `tools`, as the working directory throughout. The checked-in design opens in KiCad without running Python. Run generators in a copy if you edited the PCB or schematic by hand. They replace their outputs. Keep the source and exported files together.

## Environment

The validation run used macOS, KiCad 10.0.3 with its standard footprint and 3D libraries, Apple clang with C++17, Python 3.12.11 and Node 25.9.0. The default library path is for the macOS bundle. Elsewhere set `K` to the directory containing the KiCad 10 `footprints` directory, for example `/usr/share/kicad`. Check that `kicad-cli` and the compiler are on PATH. The library version matters for land patterns and STEP paths.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r tools/requirements.txt
npm ci --prefix tools
kicad-cli version
```

## Regenerate

The shared stack dimensions in `tools/stackup.py` drive the PCB, RF model and enclosure geometry. Verify the named stack against the fabricator’s current construction before changing widths. The release check compares the saved KiCad copper and dielectric layers and Gerber job thickness with that model.

```sh
set -e
mkdir -p hardware mechanical checks site
build=$(mktemp -d)
export KICAD_CONFIG_HOME="$build/settings" KICAD_CACHE_HOME="$build/cache" KICAD_DOCUMENTS_HOME="$build/docs"
c++ -std=c++17 -O3 tools/route.cpp -o "$build/router"
python tools/board.py "$build/router" > "$build/routing.log"
cat "$build/routing.log"
if grep -q '^failed ' "$build/routing.log"; then exit 1; fi
python tools/schematic.py
python tools/case.py
sh tools/export.sh
python tools/fit.py
python tools/detail.py
python tools/layers.py
python tools/impedance.py
python tools/rf.py
python tools/tune.py
tools/node_modules/.bin/esbuild tools/viewer.js --bundle --loader:.glb=binary --minify --outfile=site/assembly.js
python tools/inline.py PHC-demo.html
python tools/release.py
node tools/test.cjs
```

- `design.py` owns pin assignments, strings, land patterns, locations and component envelopes. Each part checks pad numbers against its pin map. `board.py` builds the PCB, project, footprint library, net list and routing jobs. `schematic.py` builds symbols and named connections from the same assignments. Schematic parity is a consistency check. A wrong assignment at the source can pass both checks.
- The router uses 50 µm cells, prioritized fanout, clearance masks and multiple allowed track widths. `neck` indicates a narrower track than requested by the routing job. Inspect these locations, the load current and nearby reference planes. `traces.py` simplifies copper paths. KiCad refills the zones, saves the board and checks the saved file again. The generated board must pass all three electrical and layout commands in `export.sh` before processing the exports.
- `case.py` uses the same component coordinates. It verifies CAD solids, checks positive-volume overlap of the represented envelopes, then reloads the printable mesh files. The separate `fit.py` check imports both saved STEP files, mirrors KiCad's board about the X axis and aligns the substrate midplane to the carrier. It checks the substrate and 198 placed components against 21 enclosure and accessory solids. It uses the maximum speaker and actuator body sizes and six nominal mounting layers. The cut outlines in `mechanical/templates.svg` follow the frame dimensions in `case.py`. The screws are visual models with intentional thread engagement. The clearance test excludes them, wiring, flex bends, component-level lead detail, adhesive compression, microphone seal and manufacturing variation.
- `detail.py` consumes the initial case GLB and replaces its component proxies with the KiCad STEP parts. It invokes `finish.py` for the viewing mesh fillets, surface textures and materials. `accessories.py` builds the presentation models for the pack, speaker and actuator. The fit checks and manufacturing exports still use the envelopes in `case.py`. `poster.cjs` renders the simulator frame for the standalone GLB. Run `detail.py` once after each fresh case build.
- `layers.py` generates both outside views and all inside layers from KiCad plots. `impedance.py`, `rf.py` and `tune.py` write the RF evidence described in [RF.md](../hardware/RF.md). The sourcing snapshot is curated. Review new part groups and refresh the distributor data if the design changes.
- The viewer build embeds the current GLB. The optional argument to `inline.py` is an output HTML filename for just the simulator. `release.py` checks positions against the source table, extracts track sums and via counts from KiCad 10, groups the parts and builds the fabrication review, print and project archives. It combines `mechanical/accessories.csv` with `hardware/sourcing.csv` to create `hardware/shopping-list.csv`. Run `sh tools/pages.sh` after packaging to stage the guide and downloads for Pages. It verifies existing check reports and requires the Rev C population counts. It checks the radio, NAND and input expander connections on the saved PCB and derives the alternate U15 assembly and BOM from `hardware/storage.csv`. Always run fresh checks first. The packaged pages omit the link to the containing archive. The JavaScript tests exercise the simulator on a canvas, inspect local links, load the GLB and check part positions and embedded assets.
- `checks/routing.csv` gives total planar copper segment length per net, excluding via barrels, component internals and zones. Multi-drop totals include branches. These are not propagation delays. The two routed DSI clock legs differ by 0.943 mm and the data legs by 0.041 mm. USB D+ and D− use different layer paths and have unequal track lengths. Review coupling, skew, return continuity, RF transitions, supply necks and impedance before fabrication.
- Timestamps, generated identifiers and floating point output may differ across builds. The archive is an engineering handoff. It does not confer production approval.

## Offline map

The checked-in [London layers](../site/offline-map.js) are derived from © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). The demo draws them locally. Its sample track and labels use metres east and south of 51.502° N, 0.121° W. Each path starts with an absolute coordinate pair followed by relative steps. The export retains selected feature outlines with metre precision and omits polygon holes. This illustrative map is unsuitable for navigation.

To refresh the layers, use [Geofabrik's Greater London extract](https://download.geofabrik.de/europe/united-kingdom/england/greater-london.html) and Osmium. The original build used `greater-london-261201.osm.pbf` and Osmium 1.19.1. Check the sample track and labels when changing snapshots.

```sh
build=$(mktemp -d)
osmium extract -b '-0.139,51.49,-0.103,51.514' -s smart greater-london-261201.osm.pbf -o "$build/london.osm.pbf"
osmium export "$build/london.osm.pbf" -o "$build/london.geojson"
python tools/map.py "$build/london.geojson"
python tools/inline.py PHC-demo.html
node tools/test.cjs
```

## Check source formatting

```sh
ruff format --check tools/*.py
ruff check --select F tools/*.py
clang-format --dry-run --Werror tools/route.cpp
shfmt -d tools/export.sh tools/pages.sh
sh -n tools/export.sh
tools/node_modules/.bin/prettier --check site/build.html site/index.html site/style.css site/sim.js site/atlas.js tools/viewer.js tools/test.cjs tools/poster.cjs tools/package.json README.md tools/BUILD.md hardware/RF.md
```

Use `ruff format`, `clang-format -i`, `shfmt -w` and Prettier's `--write` to apply changes. Leave machine exports, vendored files and bundled assets in their native formats.

## Credits

The [Espressif KiCad library](https://github.com/espressif/kicad-libraries/tree/main/footprints/Espressif.pretty) supplied the original ESP32-P4 land pattern in [P4.kicad_mod](P4.kicad_mod). See [Espressif license](LICENSE-Espressif.md). Other stock land patterns are from the [KiCad libraries](https://www.kicad.org/libraries/license/). Both use CC BY-SA 4.0 with the electronic design exception. Derived footprints use the original pad geometry with generated fabrication outlines, courtyards, identifiers and model references. The product page embeds [Three.js](../site/LICENSE-Three.txt), [Manrope](../site/LICENSE-Manrope.txt) and [IBM Plex Mono](../site/LICENSE-Plex.txt). See the [engineering notes](../README.md) for electrical sources.
