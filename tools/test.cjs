const assert = require("node:assert/strict");
const fs = require("node:fs");
const { pathToFileURL } = require("node:url");
const { JSDOM } = require("jsdom");
const { createCanvas, loadImage } = require("@napi-rs/canvas");
const read = (file) => fs.readFileSync(file, "utf8");
async function test() {
  const dom = new JSDOM(read("site/index.html"), {
    runScripts: "outside-only",
    pretendToBeVisual: true,
  });
  const w = dom.window,
    d = w.document;
  const surfaces = new WeakMap();
  w.HTMLCanvasElement.prototype.getContext = function () {
    if (!surfaces.has(this)) {
      const ctx = createCanvas(this.width, this.height).getContext("2d");
      const draw = ctx.drawImage.bind(ctx);
      ctx.drawImage = (c, ...args) => draw(surfaces.get(c).canvas, ...args);
      surfaces.set(this, ctx);
    }
    return surfaces.get(this);
  };
  d.fonts = { ready: Promise.resolve() };
  w.matchMedia = () => ({ matches: false });
  let step;
  w.setInterval = (fn) => {
    step = fn;
  };
  let time = 0;
  Object.defineProperty(w.performance, "now", { value: () => time });
  const find = (s) => d.querySelector(s);
  const display = find("#lcd").getContext("2d");
  const written = [];
  const fillText = display.fillText.bind(display);
  display.fillText = (value, ...args) => {
    written.push(value);
    fillText(value, ...args);
  };
  const onScreen = (value) =>
    assert(written.includes(value), JSON.stringify(written));
  const click = (selector) => {
    const button = find(selector);
    assert(button, selector);
    written.length = 0;
    button.click();
  };
  const tap = (name) => click('#touch [aria-label="' + name + '"]');
  const advance = (ms) => {
    time += ms;
    written.length = 0;
    step();
  };
  w.eval(read("site/offline-map.js"));
  w.eval(read("site/sim.js"));
  assert.equal(find("#backlight, .ledCaption"), null);
  const image = () => surfaces.get(find("#lcd")).canvas.toBuffer("image/png");
  const statusPixels = () => display.getImageData(260, 0, 340, 56).data;
  const status = statusPixels();
  const fixedIndicators = () => display.getImageData(340, 0, 260, 56).data;
  const clockAndBattery = fixedIndicators();
  const view = () => find("#demo").dataset.view;
  const touring = () => find("#demo").dataset.touring === "true";
  const buttons = () =>
    Array.from(d.querySelectorAll("#touch button"), (b) => b.ariaLabel);
  const initial = image();
  onScreen("London");
  assert.deepEqual(buttons(), [
    "Messages",
    "Map",
    "Radio",
    "Compass",
    "Recorder",
    "Settings",
  ]);
  assert.equal(find("#home,#tour,#zoom"), null);
  assert.equal(d.querySelectorAll("#demo button:not(.slab *)").length, 1);
  assert.equal(find(".key").ariaLabel, "Home");
  assert.equal(find("#reset").ariaLabel, "Replay tour");
  assert(touring());
  for (const [ms, screen] of [
    [5100, "Messages"],
    [7600, "Messages"],
    [11100, "Map"],
    [20100, "Compass"],
    [27100, "Radio"],
    [33100, "Recorder"],
    [39100, "Settings"],
    [44100, "Settings"],
    [48100, "Settings"],
    [51100, "home"],
  ]) {
    time = ms;
    step();
    assert.equal(view(), screen);
    assert.deepEqual(statusPixels(), status, screen);
    if (ms === 7600) assert(Number(find("#lcd").dataset.glow) > 1);
    if (ms === 44100) assert(buttons().includes("Wi-Fi off"));
    if (ms === 48100) assert(buttons().includes("Bluetooth off"));
  }
  click(".down");
  click(".key");
  assert.equal(view(), "home");
  assert(!touring());
  click("#reset");
  advance(12000);
  assert.equal(view(), "Map");
  onScreen("London Eye");
  assert.deepEqual(buttons(), ["Zoom in", "Zoom out", "Recenter"]);
  const beforeZoom = image();
  tap("Zoom in");
  assert(!touring());
  assert(!image().equals(beforeZoom));
  tap("Zoom out");
  assert(image().equals(beforeZoom));
  const touch = find("#touch");
  touch.getBoundingClientRect = () => ({ width: 300 });
  touch.setPointerCapture = () => {};
  function pointer(type, x, y) {
    const event = new w.Event(type, { bubbles: true });
    Object.assign(event, {
      clientX: x,
      clientY: y,
      pointerId: 1,
      isPrimary: true,
    });
    touch.dispatchEvent(event);
  }
  pointer("pointerdown", 120, 100);
  pointer("pointermove", 200, 150);
  pointer("lostpointercapture", 200, 150);
  assert(!image().equals(beforeZoom));
  tap("Recenter");
  assert(image().equals(beforeZoom));
  advance(25000);
  assert.equal(view(), "Map");
  assert(!image().equals(beforeZoom));
  onScreen("OFFLINE");
  advance(330000);
  onScreen("Arrived");
  onScreen("At the London Eye");
  click(".key");
  click("#reset");
  assert(initial.equals(image()));
  advance(22000);
  tap("Lock bearing");
  assert(!touring());
  assert.deepEqual(buttons(), ["Clear bearing"]);
  const lock = written.find((s) => s.startsWith("LOCKED"));
  assert(lock);
  const compass = image();
  advance(9000);
  onScreen(lock);
  assert(!image().equals(compass));
  tap("Clear bearing");
  click(".key");
  assert.equal(view(), "home");
  click("#reset");
  advance(11500);
  click("#touch");
  advance(18000);
  assert.equal(view(), "Map");
  click(".key");
  tap("Messages");
  tap("Reply");
  tap("On my way.");
  onScreen("On my way.");
  tap("Open map");
  advance(2100);
  assert.equal(find("#lcd").dataset.rgb, "#ff7402");
  advance(900);
  assert.equal(find("#lcd").dataset.rgb, "#458aff");
  click(".key");
  tap("Messages");
  onScreen("Copy. See you there!");
  tap("Reply");
  tap("Cancel");
  click(".key");
  tap("Radio");
  tap("868.400 MHz");
  onScreen("868.400");
  tap("Hold");
  const held = image();
  advance(2000);
  assert(held.equals(image()));
  tap("+ 50");
  onScreen("868.450");
  tap("Resume");
  click(".key");
  tap("Compass");
  assert.deepEqual(buttons(), ["Lock bearing"]);
  click(".sleep");
  assert.equal(find("#lcd").dataset.glow, "0");
  tap("Wake screen");
  onScreen("Compass");
  find(".key").dispatchEvent(
    new w.KeyboardEvent("keydown", { key: "Escape", bubbles: true }),
  );
  tap("Recorder");
  tap("Record");
  advance(2500);
  tap("Stop");
  onScreen("00:02.5");
  tap("Play");
  advance(1000);
  onScreen("PLAYING");
  advance(1600);
  onScreen("READY");
  tap("Record");
  advance(31000);
  onScreen("00:30.0");
  onScreen("READY");
  click(".key");
  tap("Settings");
  tap("Wi-Fi · Basecamp");
  tap("South Bank · Saved");
  onScreen("Connecting…");
  tap("Wi-Fi off");
  advance(1500);
  assert.deepEqual(buttons(), ["Wi-Fi on", "Back to Settings"]);
  assert.notDeepEqual(statusPixels(), status);
  assert.deepEqual(fixedIndicators(), clockAndBattery);
  tap("Wi-Fi on");
  tap("Visitor Wi-Fi · Open");
  advance(1300);
  tap("Visitor Wi-Fi · Connected");
  tap("South Bank · Saved");
  click(".key");
  advance(1300);
  assert.deepEqual(statusPixels(), status);
  tap("Settings");
  onScreen("South Bank");
  tap("Bluetooth · On");
  tap("Pocket GPS · Pair");
  tap("Back to Bluetooth");
  tap("Pocket GPS · Pair");
  tap("Cancel");
  tap("Pocket GPS · Pair");
  tap("Pair");
  onScreen("Pairing…");
  advance(1400);
  assert.notDeepEqual(statusPixels(), status);
  tap("Pocket GPS · Connected");
  assert.deepEqual(fixedIndicators(), clockAndBattery);
  tap("Disconnect");
  tap("Pocket GPS · Paired");
  tap("Connect");
  advance(1400);
  tap("Bluetooth off");
  tap("Bluetooth on");
  tap("Pocket GPS · Paired");
  tap("Forget");
  assert(buttons().includes("Pocket GPS · Pair"));
  tap("Back to Settings");
  tap("Wallpaper · Dusk");
  onScreen("Day");
  tap("Key light · On");
  assert.equal(find("#lcd").dataset.glow, "0");
  tap("Distance · Metres");
  click(".key");
  tap("Map");
  onScreen("300 ft");
  click("#reset");
  assert(initial.equals(image()));
  assert(touring());
  for (const app of buttons()) {
    tap(app);
    assert.equal(view(), app);
    assert(!touring());
    click(".key");
    assert.equal(view(), "home");
  }
  w.eval(read("site/parts.js"));
  w.eval(read("site/atlas.js"));
  assert.equal(d.querySelectorAll("#topMap li").length, 32);
  assert.equal(d.querySelectorAll("#bottomMap li").length, 3);
  assert.equal(w.phcBodies.length, 219);
  for (const [ref, value, group, back, x, y, width, height] of w.phcBodies) {
    const side = back ? "#bottomMap" : "#topMap";
    const region = find(side + ' [data-part="' + ref + '"]');
    assert(region, ref);
    assert.equal(Number(region.getAttribute("x")) + width / 2, x);
    assert.equal(Number(region.getAttribute("y")) + height / 2, y);
    const tip = find(side + " .part-name");
    region.dispatchEvent(new w.Event("pointerenter"));
    assert(!tip.hidden);
    assert(
      tip.textContent.startsWith(ref + " · ") &&
        tip.textContent.includes(value),
    );
    region.dispatchEvent(new w.Event("pointerleave"));
    assert(tip.hidden);
  }
  const refs = new Set();
  for (const [ref, , back, x, y, a, b] of w.phcLocations) {
    assert(!refs.has(ref));
    refs.add(ref);
    const side = back ? "#bottomMap" : "#topMap";
    const marker = find(side + ' [data-callout="' + ref + '"]');
    marker.dispatchEvent(new w.Event("pointerenter"));
    const row = find(side + " li.selected");
    assert.equal(row.children[1].textContent, ref);
    marker.dispatchEvent(new w.Event("pointerleave"));
    row.focus();
    assert.equal(
      find(side + " .part-name strong").textContent,
      ref + " · " + row.children[2].textContent,
    );
    row.blur();
    assert(!find(side + " li.selected"));
    for (const [other, , , reverse, cx, cy, width, height] of w.phcBodies) {
      if (reverse !== back || other === ref) continue;
      const dx = Math.max(0, Math.abs(cx - a) - width / 2);
      const dy = Math.max(0, Math.abs(cy - b) - height / 2);
      assert(Math.hypot(dx, dy) > 45, ref + " marker hides " + other);
    }
    const record = read("hardware/parts.csv")
      .split("\n")
      .find((r) => r.startsWith(ref + ","));
    const [, , , face, px, py] = record.split(",");
    assert.equal(face, back ? "B" : "F");
    assert.equal(x, Math.round(1288 + 30.18 * (px - 39) * (back ? -1 : 1)));
    assert.equal(y, Math.round(884 + 30.18 * (py - 26)));
    for (const [other, , rev, , , cx, cy] of w.phcLocations)
      if (rev === back && ref !== other)
        assert(Math.hypot(cx - a, cy - b) > 88, ref + " overlaps " + other);
  }
  for (const image of d.querySelectorAll("img"))
    assert(fs.existsSync("site/" + image.getAttribute("src")));
  const project = "https://github.com/pavel-d/phc";
  const githubLink = find('header a[href="' + project + '"]');
  assert(githubLink?.textContent.includes("GitHub"));
  for (const link of d.querySelectorAll("a[href]")) {
    if (link === githubLink || link.matches(".sim-info a")) continue;
    const dest = link.getAttribute("href");
    if (dest.startsWith("#")) assert(find(dest), dest);
    else if (dest !== "../PHC-01.zip" || fs.existsSync("PHC-01.zip"))
      assert(fs.existsSync("site/" + dest), dest);
  }
  assert(find('#files a[href="build.html"]'));
  assert(find('#files a[download][href="../PHC-demo.html"]'));
  const standalone = read("PHC-demo.html");
  assert(
    standalone.includes(read("site/sim.js")) &&
      standalone.includes(read("site/offline-map.js")),
    "Stale standalone simulator",
  );
  const guide = new JSDOM(read("site/build.html")).window.document;
  assert.equal(guide.querySelectorAll("main section").length, 8);
  for (const link of guide.querySelectorAll("a[href]")) {
    const href = link.getAttribute("href");
    if (href.startsWith("https://")) continue;
    if (href.startsWith("#")) assert(guide.querySelector(href), href);
    else if (href !== "../PHC-01.zip" || fs.existsSync("PHC-01.zip"))
      assert(fs.existsSync("site/" + href), href);
  }
  guide.defaultView.close();
  await d.fonts.ready;
  w.close();
  console.log(
    "PASS   six interactive apps, device controls, tour, RGB glow, 219 part regions, 35 labels, image and file links",
  );
  globalThis.self = globalThis;
  globalThis.createImageBitmap = async (blob) =>
    loadImage(Buffer.from(await blob.arrayBuffer()));
  const { GLTFLoader } = await import(
    pathToFileURL(require.resolve("three/examples/jsm/loaders/GLTFLoader.js"))
  );
  const glb = fs.readFileSync("mechanical/PHC.glb");
  const { scene } = await new GLTFLoader().parseAsync(
    glb.buffer.slice(glb.byteOffset, glb.byteOffset + glb.byteLength),
    "",
  );
  let count = 0;
  scene.traverse((o) => {
    if (!o.isMesh) return;
    count++;
    assert(o.geometry.attributes.color);
    assert(
      /^(pcb|battery|tray|bezel|glass|screws|cap|wire|mount)_/.test(o.name),
      o.name,
    );
  });
  for (const name of [
    "pcb_U1",
    "pcb_U4",
    "pcb_U6",
    "pcb_U14",
    "pcb_U15",
    "pcb_U16",
    "pcb_tracksF",
    "pcb_tracksB",
    "tray_LRA",
    "wire_J2",
    "pcb_D1",
    "glass_active",
    "tray_tray",
    "bezel_bezel",
  ])
    assert(scene.getObjectByName(name));
  assert.equal(count, 274);
  assert.equal(scene.getObjectByName("PHC").scale.x, 0.001);
  // Sample both sides of each inner lip on the actual GLB, in CAD millimetres.
  const { Box3, Raycaster, Vector3 } = await import("three");
  scene.updateMatrixWorld(true);
  const ray = new Raycaster();
  for (const [x, y, part] of [
    [7.1, 26, "bezel_bezel"],
    [8.2, 26, "glass_glass"],
    [66.9, 26, "glass_glass"],
    [68.1, 26, "bezel_bezel"],
    [37.58, 4, "bezel_bezel"],
    [37.58, 5, "glass_glass"],
    [37.58, 47, "glass_glass"],
    [37.58, 48, "bezel_bezel"],
    [37.13, 26, "glass_active"],
  ]) {
    ray.set(new Vector3(x / 1000, y / 1000, 0.02), new Vector3(0, 0, -1));
    assert.equal(
      ray.intersectObject(scene, true)[0]?.object.name,
      part,
      `front surface at ${x}, ${y}`,
    );
  }
  const shell = scene.getObjectByName("bezel_bezel");
  assert(shell.material.normalMap?.image.width === 192 && shell.material.map);
  assert(shell.geometry.attributes.normal);
  assert(scene.getObjectByName("cap_action").material.emissiveMap);
  assert(
    scene.getObjectByName("glass_active").material.emissiveMap.image.width ===
      600,
  );
  assert(scene.getObjectByName("screws_M1_6_1").material.metalness > 0.8);
  assert(scene.getObjectByName("battery_cell").material.normalMap);
  assert(scene.getObjectByName("tray_LRA_film").material.map);
  assert(scene.getObjectByName("battery_speaker_plate").material.map);
  assert(scene.getObjectByName("battery_tips").material.metalness > 0.7);
  for (const [lead, count] of [
    ["pack", 3],
    ["motor", 2],
    ["speaker", 2],
  ]) {
    for (let i = 0; i < count; i++) {
      const wire = scene.getObjectByName("wire_" + lead + i);
      assert(wire.geometry.attributes.normal, wire.name);
    }
  }
  assert(
    scene.getObjectByName("battery_speaker_plate").material.metalness > 0.7,
  );
  // Both faces of the speaker matter. The diaphragm faces the rear slots.
  const speaker = scene
    .getObjectByName("PHC")
    .getObjectsByProperty("isMesh", true)
    .filter((o) => o.name.startsWith("battery_speaker"));
  for (const [z, direction, part] of [
    [0, 1, "battery_speaker_diaphragm"],
    [0.01, -1, "battery_speaker_plate"],
  ]) {
    ray.set(new Vector3(0.0666, 0.041, z), new Vector3(0, 0, direction));
    assert.equal(ray.intersectObjects(speaker)[0]?.object.name, part);
  }
  // Check the whole pack and speaker, and the rigid can without its flexible tab.
  for (const [name, size, center] of [
    ["battery_cell", [34, 37, 4], [35.5, 25, 4.35]],
    ["battery_speaker", [12, 5.5, 3], [66.6, 41, 3.15]],
    ["tray_LRA", [8, 8, 3.3], [65.5, 26.4, 3]],
  ]) {
    const bounds = new Box3();
    scene.traverse((o) => {
      if (
        o.isMesh &&
        (o.name === name ||
          (name !== "tray_LRA" && o.name.startsWith(name + "_")))
      )
        bounds.expandByObject(o);
    });
    for (const [actual, expected] of [
      [bounds.getSize(new Vector3()), size],
      [bounds.getCenter(new Vector3()), center],
    ]) {
      assert(
        actual.multiplyScalar(1000).distanceTo(new Vector3(...expected)) <
          0.001,
        name + " " + actual.toArray(),
      );
    }
  }
  const installed = {
    bezel_bezel: [39, 26, 11.775],
    tray_tray: [39, 26, 4.875],
    cap_action: [72.5, 26, 12.745],
    cap_plus: [0.4125, 36, 7.475],
    cap_minus: [0.4125, 16, 7.475],
    cap_sleep: [28, 51.275, 7.475],
    pcb_carrier: [39, 26, 8.95],
    mount_grilleTape: [66.6, 41, 1.25],
    mount_baffle: [66.6, 41, 1.375],
    mount_speakerSeal: [66.6, 41, 1.55],
    mount_cellTape: [35.5, 25, 2.25],
    mount_motorTape: [65.5, 26.4, 1.275],
    mount_lensTape: [37.58, 26, 12.9],
  };
  for (const [name, center] of Object.entries(installed)) {
    const geometry = scene.getObjectByName(name).geometry;
    geometry.computeBoundingBox();
    const bounds = geometry.boundingBox;
    const actual = bounds.getCenter(bounds.min.clone()).toArray();
    for (let i = 0; i < 3; i++)
      assert(
        Math.abs(actual[i] - center[i]) < 0.001,
        name + " center " + actual,
      );
  }
  assert(
    read("site/assembly.js").includes(glb.toString("base64")),
    "Stale 3D bundle",
  );
  const page = read("site/PHC.html");
  assert(
    ["offline-map", "sim", "parts", "atlas"].every((s) =>
      page.includes(read("site/" + s + ".js")),
    ) &&
      [
        "bottom.png",
        "terrain.svg",
        ...Array.from({ length: 6 }, (_, i) => "layer" + (i + 1) + ".svg"),
      ].every((s) =>
        page.includes(fs.readFileSync("site/" + s).toString("base64")),
      ) &&
      page.includes(fs.readFileSync("site/board.png").toString("base64")) &&
      page.includes(glb.toString("base64")),
    "Stale portable page",
  );
  console.log(
    "PASS   Three.js decoded",
    count,
    "individually named meshes with colors",
  );
}
test().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
