import * as T from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import binary from "../mechanical/PHC.glb";
async function show() {
  const model = document.getElementById("model"),
    label = document.getElementById("phase");
  const renderer = new T.WebGLRenderer({
    canvas: model,
    alpha: true,
    antialias: true,
    powerPreference: "low-power",
  });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = T.PCFShadowMap;
  const scene = new T.Scene(),
    camera = new T.OrthographicCamera(-70, 70, 60, -60, 1, 500);
  const env = new T.PMREMGenerator(renderer),
    room = new RoomEnvironment();
  // Narrow studio strips trace the moulded lips as the viewing angle changes.
  for (const [x, y, z, w, h] of [
    [-5, 4, 2, 1, 11],
    [5, 6, 1, 0.7, 14],
    [0, 5, -6, 9, 1],
  ]) {
    const strip = new T.Mesh(
      new T.PlaneGeometry(w, h),
      new T.MeshBasicMaterial({
        color: new T.Color(4.1, 4.3, 4.7),
        side: T.DoubleSide,
      }),
    );
    strip.position.set(x, y, z);
    strip.lookAt(0, 0, 0);
    room.add(strip);
  }
  scene.environment = env.fromScene(room, 0.04).texture;
  scene.environmentIntensity = 0.56;
  env.dispose();
  room.dispose();
  const { scene: cad } = await new GLTFLoader().parseAsync(binary.buffer, "");
  // GLB root converts the CAD millimetres to metres. The camera works in millimetres.
  cad.getObjectByName("PHC").scale.setScalar(1);
  scene.add(cad);
  cad.position.set(-39, -26, -7);
  const lcd = document.getElementById("lcd"),
    texture = new T.CanvasTexture(lcd);
  texture.colorSpace = T.SRGBColorSpace;
  texture.flipY = false;
  const display = cad.getObjectByName("glass_active");
  // The same anti-reflective cover spans the matrix and its black mask.
  for (const surface of [display, cad.getObjectByName("glass_glass")]) {
    const original = surface.material;
    surface.material = new T.MeshPhysicalMaterial({
      vertexColors: original.vertexColors,
      color: original.color,
      emissive: original.emissive,
      emissiveMap: surface === display ? texture : null,
      roughness: original.roughness,
      specularIntensity: 0.18,
      envMapIntensity: 0.18,
      flatShading: surface === display,
    });
    original.dispose();
  }
  const key = new T.DirectionalLight(0xfff1dc, 2.2);
  key.position.set(-36, 65, 85);
  key.castShadow = true;
  Object.assign(key.shadow.camera, {
    top: 85,
    bottom: -85,
    left: -85,
    right: 85,
    near: 1,
    far: 280,
  });
  key.shadow.mapSize.set(1536, 1536);
  key.shadow.normalBias = 0.065;
  key.shadow.bias = -0.00023;
  const rim = new T.DirectionalLight(0xa2e5ff, 2.1);
  rim.position.set(50, -20, -75);
  const backlight = new T.PointLight(0xff760c, 13, 12);
  scene.add(key, rim, backlight);
  const layers = {
    tray: -40,
    battery: -19,
    pcb: -2,
    glass: 14,
    bezel: 29,
    cap: 28,
    screws: 44,
    wire: -2,
  };
  // Separate thin adhesive parts for the cutaway, keeping them in assembly order.
  const offsets = {
    mount_lensTape: 22,
    mount_cellTape: -30,
    mount_motorTape: -30,
    mount_grilleTape: -36,
    mount_baffle: -31,
    mount_speakerSeal: -26,
  };
  cad.updateMatrixWorld(true);
  const markers = [
    ["battery_cell", "J8 · Battery"],
    ["battery_speaker", "J4 · Speaker"],
    ["tray_LRA", "J9 · Haptics"],
  ].map(([name, title]) => {
    const el = document.createElement("span");
    el.className = "callout";
    el.textContent = title;
    el.hidden = true;
    model.after(el);
    const object = cad.getObjectByName(name);
    return {
      el,
      point: new T.Box3().setFromObject(object).getCenter(new T.Vector3()),
    };
  });
  const all = [];
  cad.traverse((o) => {
    if (!o.isMesh) return;
    // The loose leads and actuator travel with the pack. Only the antenna
    // coax fades away when its two ends move to separate layers.
    const group = /^(tray_LRA|wire_(pack|speaker|motor))/.test(o.name)
      ? "battery"
      : o.name.split("_")[0];
    const delta =
      offsets[o.name] ??
      (group === "cap" && o.name !== "cap_action" ? -2 : layers[group]);
    if (!Number.isFinite(delta)) throw Error(o.name);
    const mat = o.material;
    if (mat.normalMap) {
      mat.normalScale.setScalar(0.82);
      mat.map.anisotropy = mat.normalMap.anisotropy = Math.min(
        8,
        renderer.capabilities.getMaxAnisotropy(),
      );
    }
    if (group === "wire") {
      // GLTFLoader shares the jacket material with the visible accessory leads.
      o.material = mat.clone();
      o.material.transparent = true;
    }
    o.castShadow = !o.name.includes("tracks") && o !== display;
    o.receiveShadow = true;
    all.push({ o, z: o.position.z, delta, group });
  });
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  let elapsed = 0,
    last = 0,
    visible = true;
  function render() {
    // Hold the seated tray still while the camera visits each accessory.
    const clock = reduce ? 8 : elapsed % 50;
    const t = clock < 23 ? clock : Math.max(23, clock - 14);
    const move = (start, end) => T.MathUtils.smootherstep(clock, start, end);
    const pouch = move(23, 25) - move(27, 29.5);
    const speaker = move(27, 29.5) - move(31.5, 33.5);
    const motor = move(31.5, 33.5) - move(35, 37);
    const macro = pouch + speaker + motor;
    key.intensity = 2.2 - 0.75 * macro;
    scene.environmentIntensity = 0.56 - 0.13 * macro;
    const ramp = (start, end) => T.MathUtils.smootherstep(t, start, end);
    const amount = ramp(2, 7) * (1 - ramp(30, 35));
    // At the second side view move the front stack past the edge of frame.
    // Re-seat the rear accessories before turning to look into the tray.
    const closeUp = ramp(16, 20) * (1 - ramp(26, 30));
    const face = ramp(20, 22) * (1 - ramp(24, 26));
    const orbit = 4.82;
    const a =
      -0.36 -
      orbit * ramp(0, 16) -
      (Math.PI * 2 - orbit) * ramp(30, 36) -
      0.96 * face -
      0.32 * pouch +
      0.38 * speaker -
      0.48 * motor +
      macro * 0.15 * Math.sin((clock - 25) * 1.2);
    const x = -3.5 * pouch + 27.6 * speaker + 26.5 * motor;
    const y = -1 * pouch + 15 * speaker + 0.4 * motor;
    const aim = -47 * closeUp + 5 * pouch + 3.5 * (speaker + motor);
    camera.position.set(
      x + 170 * Math.sin(a),
      y + 55 + 16 * Math.sin(a * 2) - 27 * face - 98 * speaker - 74 * motor,
      170 * Math.cos(a) + aim,
    );
    camera.lookAt(x, y, aim);
    camera.updateMatrixWorld();
    const w = model.clientWidth,
      h = model.clientHeight;
    if (!w || !h) return;
    const ratio = w / h,
      axes = camera.matrixWorld.elements;
    const extent = (i) =>
      40 * Math.abs(axes[i]) +
      27 * Math.abs(axes[i + 1]) +
      (8 + 44 * amount) * Math.abs(axes[i + 2]);
    const wide = T.MathUtils.lerp(
      Math.max(extent(4), extent(0) / ratio) * 1.16,
      Math.max(39, 52 / ratio),
      closeUp,
    );
    const frame =
      wide * (1 - macro) +
      Math.max(25, 23 / ratio) * pouch +
      Math.max(6.9, 8.6 / ratio) * speaker +
      Math.max(6.8, 7.5 / ratio) * motor;
    Object.assign(camera, {
      top: frame,
      bottom: -frame,
      left: -frame * ratio,
      right: frame * ratio,
    });
    camera.updateProjectionMatrix();
    backlight.color.set(lcd.dataset.rgb || "#ff7402");
    const glow = Number(lcd.dataset.glow || 1);
    for (const { o, z, delta, group } of all) {
      const rear = delta < -2;
      const shift = rear ? (-40 - delta) * closeUp : 110 * closeUp;
      // The front stack would cover the tray again as the camera turns head-on.
      o.visible = rear || closeUp < 1;
      o.position.z = z + (delta + shift) * amount;
      if (group === "wire") {
        o.material.opacity = Math.max(0, 1 - amount * 5);
        o.visible = o.material.opacity > 0;
      }
      if (o.name === "cap_action" || o.name === "pcb_D1") {
        o.material.emissive.copy(backlight.color);
        o.material.emissiveIntensity = glow * 1.38;
      }
    }
    for (const { el, point } of markers) {
      el.hidden = face < 0.96 || macro > 0.02;
      if (el.hidden) continue;
      const screen = point.clone();
      screen.z -= 40;
      screen.project(camera);
      el.style.left =
        Math.max(
          el.offsetWidth / 2 + 6,
          Math.min(w - el.offsetWidth / 2 - 6, ((1 + screen.x) * w) / 2),
        ) + "px";
      const offset = point.y > 10 ? -1 : 1;
      el.classList.toggle("above", offset < 0);
      el.style.top =
        ((1 - screen.y) * h) / 2 + offset * (16 + (4.5 * h) / frame) + "px";
    }
    backlight.position.set(33.5, 0, 7.75 + amount * (28 + 110 * closeUp));
    backlight.intensity = glow * 1.2;
    texture.needsUpdate = true;
    label.classList.toggle("detail", macro > 0.02);
    label.textContent =
      pouch >= 0.5
        ? "J8 · Protected Li-Po · 3.7 V"
        : speaker >= 0.5
          ? "J4 · Rear speaker · 8 Ω"
          : motor >= 0.5
            ? "J9 · Haptic actuator · 8 mm"
            : amount < 0.1
              ? "Assembled · 78 × 52 × 14 mm"
              : closeUp > 0.15
                ? "Rear tray · mounting details"
                : Math.cos(a) < -0.15
                  ? "Rear · grille and probe access"
                  : "Exploded · bezel to rear tray";
    renderer.render(scene, camera);
  }
  const resize = () => {
    renderer.setSize(model.clientWidth, model.clientHeight, false);
    render();
  };
  new ResizeObserver(resize).observe(model);
  new IntersectionObserver(([e]) => {
    visible = e.isIntersecting;
  }).observe(model);
  resize();
  function tick(t) {
    if (!visible || document.hidden) {
      last = 0;
    } else if (t - last > 41) {
      if (last) elapsed += Math.min(t - last, 150) / 1000;
      last = t;
      render();
    }
    requestAnimationFrame(tick);
  }
  if (!reduce) requestAnimationFrame(tick);
}
show().catch((e) => {
  console.warn(e);
  document.querySelectorAll("#viewport .callout").forEach((el) => el.remove());
  document.getElementById("fallback").hidden = false;
  document.getElementById("phase").textContent = "Mainboard · component side";
});
