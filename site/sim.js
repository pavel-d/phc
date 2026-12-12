// Autoplay scenes share one 600 x 450 framebuffer with the CAD model.
(() => {
  const canvas = document.getElementById("lcd"),
    ctx = canvas.getContext("2d");
  const aqua = "#7efce6",
    ice = "#def9ff",
    quiet = "#80a8ad",
    dim = "#203d42",
    warm = "#ffae55";
  const tau = 2 * Math.PI;
  const scenes = [
    {
      draw: chat,
      title: "Field messages",
      screen: "MESSAGES",
      note: "A message turns the RGB key amber and triggers a short haptic tap.",
      hue: 0,
      rgb: "#ff7402",
    },
    {
      draw: trailMap,
      title: "Trail map",
      screen: "MAP",
      note: "Follow the blue trail from North Fork to the lookout with GNSS.",
      hue: 195,
      rgb: "#458aff",
    },
    {
      draw: radio,
      title: "Radio · 868 MHz",
      screen: "SUB-GHZ",
      note: "A channel sweep over the 868 MHz band.",
      hue: 150,
      rgb: "#02d7ff",
    },
    {
      draw: compass,
      title: "Heading & motion",
      screen: "COMPASS",
      note: "The accelerometer, gyroscope and magnetometer track each turn.",
      hue: 105,
      rgb: "#26eb79",
    },
    {
      draw: audio,
      title: "Voice memo",
      screen: "AUDIO",
      note: "A digital microphone records the note. The rear speaker plays it back.",
      hue: 310,
      rgb: "#ff305b",
    },
  ];
  const el = (id) => document.getElementById(id);
  function text(s, x, y, size = 21, color = ice, align = "left") {
    ctx.fillStyle = color;
    ctx.font = size + "px Plex, monospace";
    ctx.textAlign = align;
    ctx.fillText(s, x, y);
  }
  function box(x, y, w, h, c, r = 0) {
    ctx.fillStyle = c;
    ctx.beginPath();
    ctx.roundRect(x, y, w, h, r);
    ctx.fill();
  }
  function path(points, col = aqua, width = 2) {
    ctx.strokeStyle = col;
    ctx.lineWidth = width;
    ctx.beginPath();
    points.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
    ctx.stroke();
  }
  function arc(x, y, r, color, l = 2, a = 0, b = tau) {
    ctx.beginPath();
    ctx.strokeStyle = color;
    ctx.lineWidth = l;
    ctx.arc(x, y, r, a, b);
    ctx.stroke();
  }
  function status(screen) {
    text("14:27", 24, 38, 24, aqua);
    text("/ " + screen, 135, 38, 21);
    for (let n = 0; n < 4; n++)
      box(425 + n * 7, 37 - (n + 1) * 5, 4, (n + 1) * 5, aqua);
    box(473, 18, 38, 19, quiet, 3);
    box(475, 20, 34, 15, "#071212");
    box(477, 22, 27, 11, aqua);
    box(512, 23, 3, 9, quiet);
    text("87%", 530, 36, 20);
    box(21, 55, 558, 1, dim);
  }
  function chat(t) {
    text("# ridge-team", 24, 101, 30, aqua);
    text("3 online", 573, 98, 19, quiet, "right");
    let rows = [
      ["ADA", "At the north fork. Which way?", "14:24"],
      ["YOU", "Left. Follow the blue markers.", "14:25"],
      ["ELI", "I can see the lookout.", "14:26"],
      ["ADA", "Copy. See you up there.", "14:27"],
    ];
    rows.forEach(([name, msg, time], i) => {
      let k =
        i < 2 ? 1 : Math.min(1, Math.max(0, (t - (i === 2 ? 1.1 : 3.45)) * 5));
      if (!k) return;
      ctx.globalAlpha = k;
      let y = 141 + i * 74 + 10 * (1 - k);
      if (i === 3) box(13, y - 23, 574, 71, "#15332c", 9);
      text(name, 26, y, 18, i === 1 ? warm : aqua);
      text(time, 574, y, 17, quiet, "right");
      text(msg, 26, y + 31, 24);
      ctx.globalAlpha = 1;
    });
    if (t < 3.45)
      text(t < 1.1 ? "ELI" : "ADA", 26, t < 1.1 ? 298 : 372, 18, quiet);
    if (t < 3.45)
      for (let i = 0; i < 3; i++)
        arc(
          92 + 14 * i,
          (t < 1.1 ? 292 : 366) + 2 * Math.sin(t * 8 + i),
          2,
          quiet,
          3,
        );
  }
  const trail = [
    [97, 303],
    [118, 266],
    [183, 242],
    [211, 192],
    [272, 177],
    [311, 205],
    [358, 199],
    [407, 145],
    [470, 137],
  ];
  const distances = [0];
  for (let i = 1; i < trail.length; i++) {
    const [x, y] = trail[i],
      [px, py] = trail[i - 1];
    distances.push(distances[i - 1] + Math.hypot(x - px, y - py));
  }
  function trailMap(t) {
    const total = distances.at(-1);
    const travelled = total * Math.min(1, t / 5.5);
    const end = distances.findIndex(
      (distance, i) => i > 0 && distance >= travelled,
    );
    const fraction =
      (travelled - distances[end - 1]) / (distances[end] - distances[end - 1]);
    const [px, py] = trail[end - 1],
      [nx, ny] = trail[end];
    const x = px + (nx - px) * fraction,
      y = py + (ny - py) * fraction;
    ctx.save();
    ctx.beginPath();
    ctx.roundRect(20, 68, 560, 302, 12);
    ctx.clip();
    box(20, 68, 560, 302, "#082328");
    ctx.lineJoin = ctx.lineCap = "round";
    // Elevation contours and a stream frame the two branches of the trail.
    for (let j = -9; j < 18; j++) {
      const line = [];
      for (let u = 15; u < 595; u += 5) {
        const v =
          j * 21 +
          0.32 * u +
          37 * Math.sin(u * 0.021 + j * 0.26) +
          11 * Math.sin(u * 0.045 + j * 0.3);
        line.push([u, v]);
      }
      path(line, j % 4 === 0 ? "#266060" : "#164548", j % 4 === 0 ? 2 : 1.4);
    }
    const stream = [];
    for (let u = 0; u <= 600; u += 5)
      stream.push([
        u,
        385 - 0.217 * u + 15 * Math.sin(0.03 * u) + 5 * Math.cos(0.061 * u),
      ]);
    path(stream, "#0a374d", 16);
    path(stream, "#1d7896", 6);
    ctx.setLineDash([7, 8]);
    path(
      [
        [12, 356],
        trail[0],
        [213, 293],
        [290, 242],
        [384, 259],
        [464, 192],
        [590, 175],
      ],
      quiet,
      3,
    );
    ctx.setLineDash([]);
    path(trail, "#001720", 13);
    path(trail, "#458aff", 7);
    path([...trail.slice(0, end), [x, y]], aqua, 6);
    text("NORTH FORK", 44, 343, 21, ice);
    text("LOOKOUT", 470, 109, 22, warm, "center");
    arc(470, 137, 10, warm, 5);
    text("N", 53, 105, 19, ice, "center");
    path(
      [
        [44, 139],
        [53, 115],
        [62, 139],
        [53, 133],
        [44, 139],
      ],
      ice,
      2,
    );
    path(
      [
        [452, 341],
        [452, 348],
        [552, 348],
        [552, 341],
      ],
      ice,
      2,
    );
    text("100 m", 502, 334, 18, ice, "center");
    arc(x, y, 20 + 7 * Math.sin(t * 4), "#9efff666", 3);
    arc(x, y, 10, "#03191f", 11);
    arc(x, y, 10, ice, 5);
    arc(x, y, 4, aqua, 8);
    ctx.restore();
    text("GNSS · 11 SAT", 24, 418, 23, aqua);
    text(
      travelled === total
        ? "ARRIVED"
        : Math.ceil(total - travelled) + " m to go",
      575,
      418,
      24,
      ice,
      "right",
    );
  }
  function radio(t) {
    text("868.300", 25, 120, 49, aqua);
    text("MHz", 245, 119, 22, quiet);
    text(
      -94 + Math.round(4 * Math.sin(t * 5)) + " dBm",
      571,
      116,
      22,
      warm,
      "right",
    );
    for (let i = 0; i < 9; i++) box(23 + 69 * i, 152, 1, 222, dim);
    for (let i = 0; i < 5; i++) box(23, 153 + i * 55, 553, 1, dim);
    const pts = [];
    for (let i = 0; i < 550; i++) {
      let n =
        8 * Math.sin(i * 1.83 - t * 8) +
        6 * Math.cos(i * 5.7 + t * 11) +
        4 * Math.sin(i * 0.48 + t * 2);
      for (let [x, h] of [
        [87, 38],
        [275, 171],
        [392, 72],
        [452, 44],
      ])
        n +=
          h *
          Math.exp(-(((i - x) / 9) ** 2)) *
          (0.9 + 0.1 * Math.sin(t * 4 + x));
      pts.push([24 + i, 342 - n]);
    }
    path(pts, aqua, 2.3);
    box(298, 144, 2, 236, warm);
    for (let i = 0; i < 3; i++)
      text(
        ["868.1", "868.3", "868.5"][i],
        24 + 275 * i,
        411,
        20,
        i === 1 ? warm : quiet,
        ["left", "center", "right"][i],
      );
  }
  function compass(t) {
    let angle = 43 + 42 * Math.sin(0.79 * t - 1.3);
    arc(190, 248, 145, dim, 2);
    for (let i = 0; i < 360; i += 5) {
      let a = ((i - angle) * tau) / 360;
      const pt = (r) => [190 + r * Math.sin(a), 248 - r * Math.cos(a)];
      path(
        [pt(136), pt(i % 45 ? 128 : 117)],
        i % 45 ? quiet : aqua,
        i % 45 ? 1 : 3,
      );
      if (i % 90 === 0) {
        let [x, y] = pt(97);
        text("NESW"[i / 90], x, y + 8, 25, i === 0 ? warm : ice, "center");
      }
    }
    path(
      [
        [166, 273],
        [190, 191],
        [214, 273],
        [190, 257],
        [166, 273],
      ],
      aqua,
      5,
    );
    text("HEADING", 367, 146, 19, quiet);
    text(String(Math.round(angle)).padStart(3, "0") + "°", 363, 211, 61, aqua);
    text("ROLL   " + (9 * Math.cos(t)).toFixed(1) + "°", 367, 275, 20);
    text("PITCH  " + (7 * Math.sin(t)).toFixed(1) + "°", 367, 312, 20);
    text("9 AXES", 367, 372, 19, warm);
  }
  function audio(t) {
    const play = t >= 3,
      p = (t % 3) / 3;
    text(play ? "PLAYING" : "RECORDING", 24, 112, 24, play ? aqua : warm);
    text("MEMO_014", 570, 112, 21, quiet, "right");
    for (let i = 0; i < 106; i++) {
      let h =
        10 +
        56 *
          Math.abs(Math.sin(i * 0.42) + 0.45 * Math.cos(i * 3.3)) *
          (0.65 + 0.35 * Math.cos(i * 0.17));
      box(
        33 + 5 * i,
        228 - h,
        3,
        2 * h,
        i / 106 < p ? (play ? aqua : warm) : dim,
        1,
      );
    }
    box(26, 347, 548, 2, dim);
    box(26, 346, 548 * p, 4, aqua);
    text(
      "00:0" + Math.floor(t % 3) + "." + Math.floor((t * 10) % 10),
      27,
      395,
      23,
    );
    text(play ? "SPEAKER" : "MEMS MIC", 572, 395, 21, quiet, "right");
  }
  const sceneSeconds = 6;
  const number = (n) => String(n).padStart(2, "0");
  let last = -1,
    start = performance.now();
  function draw() {
    let elapsed = (performance.now() - start) / 1000;
    const i = Math.floor(elapsed / sceneSeconds) % scenes.length,
      t = elapsed % sceneSeconds;
    const scene = scenes[i];
    if (i !== last) {
      el("scene").textContent = scene.title;
      el("note").textContent = scene.note;
      el("counter").textContent = number(i + 1) + " / " + number(scenes.length);
      el("sim").style.setProperty("--hue", scene.hue + "deg");
      canvas.dataset.rgb = scene.rgb;
      last = i;
    }
    const pulse =
      scene.draw === chat
        ? Math.max(
            ...[1.1, 3.45].map((a) => Math.exp(-(((t - a) / 0.21) ** 2))),
          )
        : 0;
    const glow = 0.7 + 0.12 * Math.sin(elapsed * 3) + 0.38 * pulse;
    el("sim").style.setProperty("--glow", glow);
    el("progress").style.transform = "scaleX(" + t / sceneSeconds + ")";
    canvas.dataset.glow = glow;
    box(0, 0, 600, 450, "#040e12");
    status(scene.screen);
    scene.draw(t);
  }
  draw();
  document.fonts.ready.then(draw);
  setInterval(() => {
    if (!document.hidden) draw();
  }, 80);
})();
