// The physical mockup and CAD model share this 600 × 450 framebuffer.
(() => {
  const canvas = document.getElementById("lcd"),
    ctx = canvas.getContext("2d");
  const aqua = "#7efce6",
    ice = "#def9ff",
    quiet = "#80a8ad",
    dim = "#203d42",
    warm = "#ffae55";
  const tau = 2 * Math.PI;
  const apps = [
    {
      name: "Messages",
      color: "#ffaf56",
      app: messages,
      hue: 0,
      rgb: "#ff7402",
    },
    { name: "Map", color: "#7cdfff", app: navigate, hue: 195, rgb: "#458aff" },
    { name: "Radio", color: "#73f3ca", app: tune, hue: 150, rgb: "#02d7ff" },
    {
      name: "Compass",
      color: "#aceb7e",
      app: bearings,
      hue: 105,
      rgb: "#26eb79",
    },
    {
      name: "Recorder",
      color: "#ff839f",
      app: recorder,
      hue: 310,
      rgb: "#ff305b",
    },
    {
      name: "Settings",
      color: "#c1adff",
      app: settings,
      hue: 230,
      rgb: "#b097ff",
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
  // Westminster Bridge to the London Eye, in the metre grid from tools/map.py.
  const city = "London",
    destination = "London Eye";
  const track = [
    [-239, 131],
    [-221, 132],
    [-206, 133],
    [-188, 133],
    [-187, 113],
    [-186, 110],
    [-178, 112],
    [48, 123],
    [71, 124],
    [74, 124],
    [74, 117],
    [76, 102],
    [81, 98],
    [82, 83],
    [87, 50],
    [86, 40],
    [88, 22],
    [94, -30],
    [96, -40],
    [100, -58],
    [106, -107],
    [109, -127],
    [113, -147],
  ];
  const distances = [0];
  for (let i = 1; i < track.length; i++) {
    const [x, y] = track[i],
      [px, py] = track[i - 1];
    distances.push(distances[i - 1] + Math.hypot(x - px, y - py));
  }
  function position(now) {
    const distance = Math.min(
      distances.at(-1),
      129 + (now - state.started) * 1.46,
    );
    const i = distances.findIndex((d) => d >= distance);
    const f = (distance - distances[i - 1]) / (distances[i] - distances[i - 1]);
    const [x, y] = track[i - 1],
      [nx, ny] = track[i];
    return {
      x: x + (nx - x) * f,
      y: y + (ny - y) * f,
      i,
      remaining: distances.at(-1) - distance,
    };
  }
  function radio(t, channel = 4) {
    text((868.1 + channel * 0.05).toFixed(3), 25, 120, 49, aqua);
    text("MHz", 245, 119, 22, quiet);
    text(
      Math.round(-119 + (342 - signalY(channel * 68.75, t)) / 6) + " dBm",
      571,
      116,
      22,
      warm,
      "right",
    );
    for (let i = 0; i < 9; i++) box(23 + 69 * i, 152, 1, 222, dim);
    for (let i = 0; i < 5; i++) box(23, 153 + i * 55, 553, 1, dim);
    const pts = [];
    for (let i = 0; i <= 550; i++) pts.push([24 + i, signalY(i, t)]);
    path(pts, aqua, 2.3);
    box(24 + channel * 68.75, 144, 2, 236, warm);
    for (let i = 0; i < 3; i++)
      text(
        ["868.1", "868.3", "868.5"][i],
        24 + 275 * i,
        411,
        20,
        i * 4 === channel ? warm : quiet,
        ["left", "center", "right"][i],
      );
  }
  function signalY(i, t) {
    let n =
      8 * Math.sin(i * 1.83 - t * 8) +
      6 * Math.cos(i * 5.7 + t * 11) +
      4 * Math.sin(i * 0.48 + t * 2);
    for (let [x, h] of [
      [68.75, 38],
      [275, 171],
      [412.5, 72],
      [481.25, 44],
    ])
      n +=
        h * Math.exp(-(((i - x) / 9) ** 2)) * (0.9 + 0.1 * Math.sin(t * 4 + x));
    return 342 - n;
  }
  function audio(t, play, p, label) {
    text(label, 24, 112, 24, play ? aqua : warm);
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
      "00:" + number(Math.floor(t)) + "." + Math.floor((t * 10) % 10),
      27,
      395,
      23,
    );
    text(play ? "SPEAKER" : "MEMS MIC", 572, 395, 21, quiet, "right");
  }
  const number = (n) => String(n).padStart(2, "0");
  const demo = el("demo"),
    touch = el("touch");
  const key = demo.querySelector(".key"),
    power = demo.querySelector(".sleep");
  const seconds = () => performance.now() / 1000;
  let sleeping = false,
    active = null,
    selected = 0;
  let state = initialState(),
    tourStart = state.started,
    sceneIndex = -1;
  function initialState() {
    return {
      started: seconds(),
      chat: [
        ["ADA", "We’re on the South Bank."],
        ["ELI", "Cross Westminster Bridge."],
        ["ADA", "Meet at the London Eye?"],
      ],
      unread: true,
      replying: false,
      incoming: null,
      zoom: 1,
      center: null,
      channel: 4,
      freeze: null,
      bearing: null,
      flashUntil: 0,
      memo: { duration: 3, mode: "ready", start: 0 },
      daylight: false,
      imperial: false,
      led: true,
      settingsPage: null,
      wifi: { enabled: true, connected: "Basecamp", pending: null },
      bluetooth: {
        enabled: true,
        connected: null,
        pending: null,
        paired: new Set(["Trail HR"]),
      },
      accessory: null,
    };
  }
  function setLabel(element, value) {
    if (element.textContent !== value) element.textContent = value;
  }
  let manualNote = "";
  function describe(title, note) {
    setLabel(el("scene"), title);
    manualNote = note;
    setLabel(
      el("note"),
      tourStart === null
        ? note
        : "Tap the screen to take control. The illuminated key returns home.",
    );
    canvas.setAttribute("aria-label", title + " · " + note);
  }
  function light(app, glow = 0.8) {
    const on = !sleeping && state.led;
    el("sim").style.setProperty("--hue", app.hue + "deg");
    el("sim").style.setProperty("--glow", on ? glow : 0);
    canvas.dataset.rgb = on ? app.rgb : "#000000";
    canvas.dataset.glow = on ? glow : 0;
    key.classList.toggle("unlit", !on);
  }
  // The tour opens the same screens as touch input. Taking control leaves
  // the current app and any background activity running.
  const timeline = [
    [0, null],
    [5, 0],
    [11, 1],
    [20, 3],
    [27, 2],
    [33, 4],
    [39, 5],
    [43, 5, "wifi"],
    [47, 5, "bluetooth"],
  ];
  function sceneAt(now) {
    const elapsed = (now - tourStart) % 51;
    return timeline.findLastIndex(([at]) => at <= elapsed);
  }
  function advanceTour(now) {
    const index = sceneAt(now);
    if (index === sceneIndex) return;
    sceneIndex = index;
    const [, app, page] = timeline[index];
    if (app === null) {
      state = initialState();
      selected = 0;
      home();
    } else {
      openApp(app);
      if (page) state.settingsPage = page;
      if (app === 0)
        state.incoming = { at: now + 2.4, body: "I’ll wait by the entrance." };
      if (app === 4) state.memo = { mode: "playing", start: now, duration: 4 };
    }
  }
  function takeControl() {
    if (tourStart === null) return;
    tourStart = null;
    demo.dataset.touring = "false";
    setLabel(el("note"), manualNote);
  }
  // The same rectangles define the rendered controls and native touch targets.
  // Keep their DOM nodes during animation so focus and in-flight taps survive.
  let targets = [],
    panelSelection = null,
    adjust;
  function target(label, x, y, w, h, run) {
    targets.push({ label, x, y, w, h, run });
  }
  function syncTargets() {
    targets.forEach(({ label, x, y, w, h, run }, i) => {
      let button = touch.children[i];
      if (!button) {
        button = document.createElement("button");
        touch.append(button);
      }
      if (button.ariaLabel !== label) button.setAttribute("aria-label", label);
      const rect = [x, y, w, h].join(",");
      if (button.dataset.rect !== rect) {
        button.dataset.rect = rect;
        button.style.cssText =
          "left:" +
          x / 6 +
          "%;top:" +
          y / 4.5 +
          "%;width:" +
          w / 6 +
          "%;height:" +
          h / 4.5 +
          "%";
      }
      button.classList.toggle("pointed", panelSelection === i);
      button.onclick = () => activate(run);
    });
    while (touch.children.length > targets.length)
      touch.lastElementChild.remove();
  }
  function activate(run) {
    takeControl();
    panelSelection = null;
    run();
    draw();
  }
  function label(s, x, y, size, color = ice, align = "left") {
    ctx.fillStyle = color;
    ctx.font = "700 " + size + "px Manrope,sans-serif";
    ctx.textAlign = align;
    ctx.fillText(s, x, y);
  }
  function controls(items, primary = 0) {
    const width = (584 - (items.length - 1) * 10) / items.length;
    items.forEach(([s, run], i) => {
      const x = 8 + i * (width + 10),
        picked = i === primary;
      box(x, 368, width, 74, picked ? active.color : "#1b2934", 14);
      label(s, x + width / 2, 415, 29, picked ? "#07111b" : ice, "center");
      target(s, x, 368, width, 74, run);
    });
  }
  function bars(x, y) {
    for (let i = 0; i < 4; i++)
      box(x + i * 8, y - 6 - i * 5, 5, 6 + i * 5, ice, 1);
    text("87%", x + 44, y, 23, ice);
    box(x + 96, y - 20, 40, 21, ice, 4);
    box(x + 99, y - 17, 34, 15, "#151b2b", 2);
    box(x + 101, y - 15, 27, 11, aqua, 1);
    box(x + 138, y - 14, 3, 9, ice, 1);
  }
  function statusBar() {
    box(0, 0, 600, 56, "#0b1321");
    if (active?.app === settings && state.settingsPage) {
      path(
        [
          [35, 14],
          [21, 28],
          [35, 42],
        ],
        active.color,
        4,
      );
      label(wireless[state.settingsPage].title, 55, 39, 30, active.color);
      if (state.accessory)
        target(
          "Back to Bluetooth",
          0,
          0,
          246,
          56,
          () => (state.accessory = null),
        );
      else target("Back to Settings", 0, 0, 246, 56, settingsRoot);
    } else if (active) label(active.name, 20, 39, 30, active.color);
    else text("THAMES · 3 ONLINE", 20, 37, 21, ice);
    if (state.bluetooth.connected)
      wirelessIcon("bluetooth", 279, 27, 0.7, "#8bbfff");
    if (state.wifi.connected) wirelessIcon("wifi", 319, 27, 0.69, ice);
    text("14:27", 352, 37, 23, ice);
    bars(440, 37);
    box(0, 55, 600, 1, "#273443");
  }
  // A fixed seed keeps the city lights and river reflections stable.
  function landscape(day) {
    let seed = 71;
    const random = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    const sky = ctx.createLinearGradient(0, 0, 0, 160);
    [
      day ? "#134978" : "#101837",
      day ? "#398bbd" : "#594683",
      day ? "#79d7ed" : "#df6783",
      day ? "#fff6c1" : "#ffb25f",
    ].forEach((c, i) => sky.addColorStop(i / 3, c));
    ctx.fillStyle = sky;
    ctx.fillRect(0, 0, 600, 196);
    if (!day)
      for (let i = 0; i < 64; i++) {
        const x = Math.floor(random() * 600),
          y = Math.floor(random() * 92);
        box(x, y, 2, 2, i % 4 ? "#fffc" : "#fff6");
        if (i % 9 === 0) {
          box(x - 2, y, 6, 2, "#fff9");
          box(x, y - 2, 2, 6, "#fff9");
        }
      }
    for (let i = -38; i <= 38; i += 2) {
      const w = Math.round(Math.sqrt(38 ** 2 - i * i));
      box(
        423 - w,
        104 + i,
        2 * w,
        2,
        day ? "#fffde4" : i < 0 ? "#ffeb9e" : "#ffcd6d",
      );
    }
    for (let i = 0; i < 30; i++) {
      const x = 190 + Math.floor(random() * 400),
        y = 63 + Math.floor(random() * 64);
      box(x, y, random() * 66, 2, day ? "#ffffff66" : "#ffa8a066");
    }
    const shadow = day ? "#194055" : "#171833",
      roof = day ? "#285568" : "#363054",
      lit = day ? "#a3ccdb" : "#ffbd77";
    for (let x = 0; x < 600; x += 14) {
      const y = 124 + Math.floor(random() * 31);
      box(x, y, 14, 168 - y, day ? "#478397" : "#70436a");
      box(x + 4, y - 4, 6, 4, roof);
    }
    // London Eye, rim, capsules and A-frame.
    arc(343, 112, 43, shadow, 3);
    for (let i = 0; i < 32; i++) {
      const a = (tau * i) / 32,
        x = 343 + Math.cos(a) * 45,
        y = 112 + Math.sin(a) * 45;
      box(Math.round(x) - 2, Math.round(y) - 2, 5, 4, shadow);
      if (i % 2 === 0)
        path(
          [
            [343, 112],
            [x, y],
          ],
          roof,
          1,
        );
    }
    path(
      [
        [323, 165],
        [343, 112],
        [363, 165],
      ],
      shadow,
      5,
    );
    arc(343, 112, 3, shadow, 4);
    // Palace of Westminster and the illuminated clock face.
    box(449, 130, 151, 38, shadow);
    for (let x = 450; x < 600; x += 9) {
      box(x, 124, 3, 10, shadow);
      box(x + 1, 138, 3, 12, lit);
    }
    box(464, 95, 26, 72, shadow);
    for (let n = 0; n < 12; n++) box(476 - n, 71 + 2 * n, 2 + 2 * n, 2, shadow);
    box(476, 61, 2, 13, shadow);
    box(461, 95, 32, 4, roof);
    box(462, 121, 30, 4, roof);
    for (const x of [465, 487]) box(x, 85, 2, 12, shadow);
    arc(477, 110, 5, "#ffe195", 9);
    path(
      [
        [473, 106],
        [477, 110],
        [483, 109],
      ],
      shadow,
      2,
    );
    for (let x = 468; x <= 486; x += 6) box(x, 129, 2, 29, roof);
    box(0, 158, 600, 8, shadow);
    box(0, 166, 600, 30, day ? "#246583" : "#272347");
    for (let i = 0; i < 148; i++) {
      const x = Math.floor(random() * 600);
      box(
        x,
        167 + Math.floor(random() * 27),
        3 + random() * 17,
        2,
        Math.abs(x - 418) < 31 ? "#ffb263b0" : day ? "#8edbfc66" : "#e78da255",
      );
    }
    const fade = ctx.createLinearGradient(0, 0, 260, 0);
    fade.addColorStop(0, "#081029cd");
    fade.addColorStop(1, "#08102900");
    ctx.fillStyle = fade;
    ctx.fillRect(0, 0, 260, 196);
  }
  const icons = [
    [
      "  ##########  ",
      " ##        ## ",
      "##          ##",
      "#  ## ## ##  #",
      "#  ## ## ##  #",
      "#            #",
      "##          ##",
      " ###########  ",
      "  ##  ##      ",
      "  #####       ",
      "  ##          ",
    ],
    [
      "    ##     ## ",
      "  ####   #### ",
      "###  #####  ##",
      "##   ###    ##",
      "##   ##  #  ##",
      "## # ##     ##",
      "##   ##  #  ##",
      "##   ###    ##",
      "##  #####   ##",
      " ####   ##### ",
      " ##       ##  ",
    ],
    [
      "      ##      ",
      "      ##      ",
      "      ##  ##  ",
      "  ##  ##  ##  ",
      "  ##  ##  ##  ",
      "# ##  ##  ## #",
      "# ##  ##  ## #",
      "  ##  ##  ##  ",
      "  ##  ##  ##  ",
      "      ##      ",
      "      ##      ",
    ],
    [
      "     ####     ",
      "   ##    ##   ",
      "  #      ###  ",
      " ##    ### ## ",
      " #   ####   # ",
      " #   #  #   # ",
      " #  ####    # ",
      " ## ###    ## ",
      "  ###     #   ",
      "   ##    ##   ",
      "     ####     ",
    ],
    [
      "     ####     ",
      "    ######    ",
      "    ######    ",
      " ## ###### ## ",
      " ## ###### ## ",
      " ##  ####  ## ",
      "  ##      ##  ",
      "   ########   ",
      "      ##      ",
      "      ##      ",
      "    ######    ",
    ],
    [
      "     ####     ",
      "  ## #### ##  ",
      "  ##########  ",
      "  ###    ###  ",
      "####  ##  ####",
      "####  ##  ####",
      "####  ##  ####",
      "  ###    ###  ",
      "  ##########  ",
      "  ## #### ##  ",
      "     ####     ",
    ],
  ];
  function launcher() {
    describe(
      "Home",
      "Tap an app to open it. The illuminated key returns home.",
    );
    light(apps[selected]);
    box(0, 0, 600, 450, "#090e1c");
    landscape(state.daylight);
    label(city, 18, 124, 64, "#fff");
    text("SAT  12 DEC", 24, 158, 23, "#ffe0b8");
    apps.forEach(({ name, color }, i) => {
      const x = 10 + (i % 3) * 196,
        y = 198 + Math.floor(i / 3) * 126;
      const chosen = i === selected;
      box(x, y, 188, 117, chosen ? color : "#1c2638", 16);
      box(x + 3, y + 3, 182, 111, chosen ? "#121928" : "#141d2e", 14);
      if (chosen) box(x + 3, y + 3, 182, 111, color + "22", 14);
      icons[i].forEach((row, j) => {
        for (let k = 0; k < row.length; k++)
          if (row[k] === "#") box(x + 66 + k * 4, y + 17 + j * 4, 4, 4, color);
      });
      if (i === 0 && state.unread) box(x + 135, y + 13, 16, 16, "#ff8139", 8);
      label(name, x + 94, y + 98, 28, "#f6f8ff", "center");
      target(name, x, y, 188, 117, () => openApp(i));
    });
    adjust = (step) => {
      selected = (selected + step + apps.length) % apps.length;
    };
  }
  function messages() {
    if (state.replying) {
      describe(
        "Quick reply",
        "Pick a reply for the Thames team. The conversation is simulated.",
      );
      const replies = [
        ["On my way.", "Copy. See you there!"],
        ["Wait for me.", "We’ll wait by the Eye."],
        ["Share my progress", "Got it. I’ll check the map."],
      ];
      replies.forEach(([message, reply], i) => {
        const y = 79 + i * 94;
        box(10, y, 580, 84, "#172232", 14);
        label(message, 32, y + 53, 30);
        text("→", 556, y + 53, 30, warm, "right");
        target(message, 10, y, 580, 84, () => {
          state.chat.push([
            "YOU",
            i === 2 ? remaining(position(seconds())) : message,
          ]);
          state.incoming = { at: seconds() + 2, body: reply };
          state.replying = false;
        });
      });
      controls([["Cancel", () => (state.replying = false)]]);
      return;
    }
    describe(
      "Field messages",
      state.incoming
        ? "Ada is typing. Return home to see the unread indicator."
        : "Reply to the team or open the route they’re following.",
    );
    label("# thames-team", 20, 111, 30);
    text(state.incoming ? "ADA ..." : "3 ONLINE", 578, 108, 22, aqua, "right");
    state.chat.slice(-3).forEach(([who, body], i) => {
      const y = 126 + 77 * i;
      box(10, y, 580, 72, who === "YOU" ? "#39291f" : "#152332", 12);
      text(who, 25, y + 26, 21, who === "YOU" ? warm : aqua);
      label(body, 24, y + 59, 26);
    });
    const route = ["Open map", () => openApp(1)];
    controls(
      state.incoming
        ? [route]
        : [route, ["Reply", () => (state.replying = true)]],
      state.incoming ? 0 : 1,
    );
  }
  const scales = [0.4, 0.55, 1, 1.6];
  // Cache the cartography separately from the route and labels. Dragging the
  // map only changes the viewport, never the position reported by the receiver.
  let baseMap;
  function renderBase() {
    const tile = document.createElement("canvas");
    tile.width = 2688;
    tile.height = 2176;
    const g = tile.getContext("2d");
    g.fillStyle = "#202735";
    g.fillRect(0, 0, tile.width, tile.height);
    g.scale(1.6, 1.6);
    g.translate(840, 680);
    g.lineJoin = g.lineCap = "round";
    function paint(layer, color, width = 0) {
      g.fillStyle = g.strokeStyle = color;
      g.lineWidth = width || 1;
      for (const coords of window.mapLayers[layer]) {
        g.beginPath();
        let [x, y] = coords;
        g.moveTo(x, y);
        for (let i = 2; i < coords.length; i += 2) {
          x += coords[i];
          y += coords[i + 1];
          g.lineTo(x, y);
        }
        if (width) g.stroke();
        else g.fill();
      }
    }
    paint("green", "#234039");
    paint("woods", "#17342f");
    paint("water", "#113154");
    paint("streams", "#184672", 7);
    paint("parking", "#303743");
    paint("buildings", "#373f4c");
    paint("buildings", "#414957", 0.9);
    g.setLineDash([5, 5]);
    paint("paths", "#647971", 1.8);
    g.setLineDash([]);
    for (const [layer, color, width] of [
      ["lanes", "#434e5b", 4],
      ["streets", "#606b79", 7],
      ["main", "#a3927e", 10],
    ]) {
      paint(layer, "#151e29", width + 3);
      paint(layer, color, width);
    }
    return tile;
  }
  const clamp = (x, min, max) => Math.min(max, Math.max(min, x));
  function camera(fix) {
    const scale = scales[state.zoom];
    const [endX, endY] = track.at(-1);
    const [x, y] = state.center ?? [
      fix.x + clamp((endX - fix.x) / 2, -122 / scale, 122 / scale),
      fix.y + clamp((endY - fix.y) / 2, -85 / scale, 85 / scale),
    ];
    const limitX = 840 - 300 / scale,
      limitY = 680 - 197 / scale;
    return [clamp(x, -limitX, limitX), clamp(y, -limitY, limitY)];
  }
  function remaining(fix) {
    if (!fix.remaining) return "At the " + destination;
    return (
      Math.ceil(fix.remaining * (state.imperial ? 3.28084 : 1)) +
      (state.imperial ? " ft" : " m") +
      " to go"
    );
  }
  function heading(now) {
    const t = now - state.started;
    return (360 + 18 + 23 * Math.sin(t * 0.51) + 4 * Math.sin(t * 1.3)) % 360;
  }
  function navigate(now) {
    describe(
      "Offline map",
      "Drag to pan. Use the side keys to zoom and the crosshair to follow your position.",
    );
    const fix = position(now),
      scale = scales[state.zoom];
    const [cx, cy] = camera(fix);
    const project = ([x, y]) => [
      300 + (x - cx) * scale,
      253 + (y - cy) * scale,
    ];
    baseMap ??= renderBase();
    ctx.save();
    ctx.beginPath();
    ctx.rect(0, 56, 600, 394);
    ctx.clip();
    ctx.drawImage(
      baseMap,
      (cx + 840 - 300 / scale) * 1.6,
      (cy + 680 - 197 / scale) * 1.6,
      (600 / scale) * 1.6,
      (394 / scale) * 1.6,
      0,
      56,
      600,
      394,
    );
    ctx.lineCap = ctx.lineJoin = "round";
    function caption(s, x, y, size, color, angle = 0) {
      const [u, v] = project([x, y]);
      ctx.font = "700 " + size + "px Manrope,sans-serif";
      const half = ctx.measureText(s).width / 2;
      const w =
        Math.abs(Math.cos(angle)) * half + Math.abs(Math.sin(angle)) * size;
      const h = Math.abs(Math.sin(angle)) * half + size;
      if (
        u - w < 4 ||
        u + w > 508 ||
        v - h < 60 ||
        v + h > 450 ||
        (u - w < 157 && v - h < 114) ||
        (u - w < 265 && v + h > 356) ||
        (u + w > 298 && v + h > 380)
      )
        return;
      ctx.save();
      ctx.translate(u, v);
      ctx.rotate(angle);
      ctx.textAlign = "center";
      ctx.lineWidth = 4;
      ctx.strokeStyle = "#101c29ed";
      ctx.strokeText(s, 0, 0);
      ctx.fillStyle = color;
      ctx.fillText(s, 0, 0);
      ctx.restore();
    }
    caption(city, -339, -211, 27, "#f4f5f8");
    caption("Big Ben", -342, state.zoom ? 133 : 185, 18, "#e1d4ff");
    caption("River Thames", -79, -106, 18, "#75beec", -1.39);
    caption("County Hall", state.zoom ? 216 : 255, 23, 18, "#e1d4ff");
    caption("South Bank", 391, -404, 24, "#f4f5f8");
    if (state.zoom > 0) {
      caption("Whitehall", -320, -40, 18, "#e4d3bd", -1.38);
      caption("Westminster Bridge", -46, 186, 17, "#e4d3bd", 0.05);
      caption("Jubilee Gardens", 202, -254, 17, "#a5d6b7");
      caption("Waterloo", 668, -126, 22, "#d9e2ee");
    }
    const route = track.map(project);
    const [x, y] = project([fix.x, fix.y]);
    path(route, "#10203b", 13);
    path(route, "#559bff", 8);
    path([...route.slice(0, fix.i), [x, y]], "#7b98b4", 7);
    const [dx, dy] = route.at(-1);
    arc(dx, dy, 9, "#192333", 10);
    arc(dx, dy, 8, warm, 7);
    const [endX, endY] = track.at(-1);
    caption(
      destination,
      endX,
      endY - (fix.remaining < 45 ? 39 : 22) / scale,
      20,
      "#ffe2b5",
    );
    arc(x, y, 26 + 2 * Math.sin(now * 3), "#53b3ff44", 12);
    ctx.save();
    ctx.translate(x, y);
    ctx.rotate((heading(now) * tau) / 360);
    ctx.beginPath();
    ctx.moveTo(0, -21);
    ctx.lineTo(15, 15);
    ctx.lineTo(0, 9);
    ctx.lineTo(-15, 15);
    ctx.closePath();
    ctx.fillStyle = "#238aff";
    ctx.fill();
    ctx.strokeStyle = "white";
    ctx.lineWidth = 4;
    ctx.stroke();
    ctx.restore();
    box(12, 68, 139, 40, "#0a1423ee", 10);
    box(26, 82, 11, 11, aqua, 6);
    text("OFFLINE", 48, 96, 21, ice);
    box(12, 364, 245, 74, "#0a1423f5", 14);
    label(fix.remaining ? destination : "Arrived", 29, 395, 25);
    text(remaining(fix), 29, 424, fix.remaining ? 22 : 20, "#8fcaff");
    const length = state.imperial ? 300 / 3.28084 : 100;
    const width = length * scale;
    box(399 - width / 2 - 15, 386, width + 30, 51, "#0b1622cc", 8);
    text(state.imperial ? "300 ft" : "100 m", 399, 410, 19, ice, "center");
    path(
      [
        [399 - width / 2, 417],
        [399 - width / 2, 424],
        [399 + width / 2, 424],
        [399 + width / 2, 417],
      ],
      ice,
      2,
    );
    adjust = (step) => {
      state.zoom = clamp(state.zoom - step, 0, scales.length - 1);
    };
    for (const [i, name] of ["Zoom in", "Zoom out", "Recenter"].entries()) {
      const v = 108 + i * 79 + (i === 2 ? 113 : 0);
      const disabled =
        (i === 0 && state.zoom === scales.length - 1) ||
        (i === 1 && state.zoom === 0);
      box(514, v - 36, 74, 72, "#0b1625ee", 15);
      if (i < 2) {
        path(
          [
            [536, v],
            [566, v],
          ],
          disabled ? quiet : ice,
          4,
        );
        if (!i)
          path(
            [
              [551, v - 15],
              [551, v + 15],
            ],
            disabled ? quiet : ice,
            4,
          );
      } else {
        const c = state.center ? ice : "#74baff";
        arc(551, v, 14, c, 3);
        arc(551, v, 3, c, 6);
        for (let j = 0; j < 4; j++) {
          const mark = (r) => [
            551 + Math.sin((j * tau) / 4) * r,
            v + Math.cos((j * tau) / 4) * r,
          ];
          path([mark(15), mark(20)], c, 3);
        }
      }
      if (!disabled)
        target(name, 514, v - 36, 74, 72, () => {
          if (i === 2) state.center = null;
          else adjust(i === 0 ? -1 : 1);
        });
    }
    ctx.restore();
  }
  let drag = null;
  touch.addEventListener("pointerdown", (event) => {
    if (active?.app !== navigate || event.target !== touch || !event.isPrimary)
      return;
    const rect = touch.getBoundingClientRect();
    drag = {
      x: event.clientX,
      y: event.clientY,
      center: camera(position(seconds())),
      ratio: 600 / rect.width / scales[state.zoom],
      id: event.pointerId,
    };
    touch.setPointerCapture(event.pointerId);
  });
  touch.addEventListener("pointermove", (event) => {
    if (drag?.id !== event.pointerId || active?.app !== navigate) return;
    state.center = [
      drag.center[0] + (drag.x - event.clientX) * drag.ratio,
      drag.center[1] + (drag.y - event.clientY) * drag.ratio,
    ];
    state.center = camera(position(seconds()));
    draw();
  });
  touch.addEventListener("lostpointercapture", () => (drag = null));

  function tune(now) {
    describe(
      "Radio · 868 MHz",
      "Tap a peak or step through the simulated spectrum in 50 kHz increments.",
    );
    const frozen = state.freeze !== null;
    ctx.save();
    ctx.translate(0, 22);
    ctx.scale(1, 0.8);
    radio(state.freeze ?? now, state.channel);
    ctx.restore();
    for (let i = 0; i < 9; i++) {
      target(
        (868.1 + i * 0.05).toFixed(3) + " MHz",
        Math.max(0, 24 + (i - 0.5) * 68.75),
        72,
        i === 0 || i === 8 ? 58 : 68.75,
        282,
        () => (state.channel = i),
      );
    }
    adjust = (step) => (state.channel = (state.channel + 9 + step) % 9);
    controls(
      [
        ["− 50", () => adjust(-1)],
        [
          frozen ? "Resume" : "Hold",
          () => (state.freeze = frozen ? null : seconds()),
        ],
        ["+ 50", () => adjust(1)],
      ],
      1,
    );
  }
  function bearings(now) {
    describe("Compass", "Lock a bearing to see how far you turn away from it.");
    const angle = heading(now);
    const degrees = (a) => String(Math.round(a) % 360).padStart(3, "0") + "°";
    const point = (a, r) => [
      166 + Math.sin(((a - angle) * tau) / 360) * r,
      212 - Math.cos(((a - angle) * tau) / 360) * r,
    ];
    box(19, 65, 294, 294, "#111f29", 147);
    arc(166, 212, 146, "#314552", 2);
    for (let i = 0; i < 360; i += 5) {
      const strong = i % 30 === 0;
      path(
        [point(i, 137), point(i, strong ? 118 : 129)],
        i === 0 ? warm : strong ? ice : quiet,
        strong ? 4 : 2,
      );
      if (i % 90 === 0) {
        const [x, y] = point(i, 93);
        label("NESW"[i / 90], x, y + 10, 29, i === 0 ? warm : ice, "center");
      }
    }
    const locked = state.bearing !== null;
    if (locked)
      path([point(state.bearing, 66), point(state.bearing, 141)], warm, 5);
    const green = active.color;
    path(
      [
        [151, 75],
        [166, 91],
        [181, 75],
      ],
      green,
      5,
    );
    path(
      [
        [146, 239],
        [166, 160],
        [186, 239],
        [166, 226],
        [146, 239],
      ],
      green,
      5,
    );
    const cardinal = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"][
      Math.round(angle / 45) % 8
    ];
    text("HEADING  " + cardinal, 345, 121, 24, quiet);
    text(degrees(angle), 339, 197, 76, green);
    if (locked) {
      const delta = Math.round(((state.bearing - angle + 540) % 360) - 180);
      text("LOCKED " + degrees(state.bearing), 345, 260, 24, warm);
      label(
        delta === 0
          ? "On bearing"
          : Math.abs(delta) + "° " + (delta > 0 ? "right" : "left"),
        345,
        307,
        30,
      );
    } else {
      text("ROLL   " + (3 * Math.cos(now)).toFixed(1) + "°", 345, 259, 23);
      text(
        "PITCH  " + (4 * Math.sin(now * 0.7)).toFixed(1) + "°",
        345,
        301,
        23,
      );
    }
    controls([
      [
        locked ? "Clear bearing" : "Lock bearing",
        () => (state.bearing = locked ? null : angle),
      ],
    ]);
  }

  function recorder(now) {
    const memo = state.memo,
      recording = memo.mode === "recording",
      playing = memo.mode === "playing";
    const elapsed = playing ? now - memo.start : memo.duration;
    describe(
      "Voice memo",
      "Record up to 30 simulated seconds, then replay the waveform. No sound is captured or played.",
    );
    ctx.save();
    ctx.translate(0, 28);
    ctx.scale(1, 0.8);
    audio(
      elapsed,
      !recording,
      recording ? elapsed / 30 : playing ? elapsed / memo.duration : 1,
      memo.mode.toUpperCase(),
    );
    ctx.restore();
    function begin(mode) {
      memo.mode = mode;
      memo.start = seconds();
      if (mode === "recording") memo.duration = 0;
    }
    if (recording || playing)
      controls([
        [
          "Stop",
          () => {
            if (recording)
              memo.duration = Math.min(
                30,
                Math.max(0.1, seconds() - memo.start),
              );
            memo.mode = "ready";
          },
        ],
      ]);
    else
      controls([
        ["Record", () => begin("recording")],
        ["Play", () => begin("playing")],
      ]);
  }
  const wireless = {
    wifi: {
      title: "Wi-Fi",
      color: "#77e7cd",
      items: ["Basecamp", "South Bank", "Visitor Wi-Fi"],
    },
    bluetooth: {
      title: "Bluetooth",
      color: "#8bbfff",
      items: ["Trail HR", "Pocket GPS", "Cadence 02"],
    },
  };
  function wirelessIcon(kind, x, y, scale, color) {
    ctx.save();
    ctx.translate(x, y);
    ctx.scale(scale, scale);
    ctx.lineCap = ctx.lineJoin = "round";
    if (kind === "wifi") {
      for (const r of [13, 22, 31])
        arc(0, 14, r, color, 4, -tau * 0.37, -tau * 0.13);
      box(-3, 10, 6, 6, color, 3);
    } else {
      path(
        [
          [-12, -11],
          [11, 10],
          [0, 19],
          [0, -19],
          [11, -10],
          [-12, 11],
        ],
        color,
        4,
      );
    }
    ctx.restore();
  }
  function settingsRoot() {
    state.settingsPage = null;
    state.accessory = null;
  }
  function settingsRow(y, name, value, run, kind = null) {
    const color = kind ? wireless[kind].color : active.color;
    box(10, y, 580, 70, "#172232", 13);
    if (kind) wirelessIcon(kind, 51, y + 35, 0.9, color);
    label(name, kind ? 91 : 31, y + 45, 28);
    label(value, kind ? 526 : 561, y + 44, 25, color, "right");
    if (kind)
      path(
        [
          [550, y + 25],
          [560, y + 35],
          [550, y + 45],
        ],
        quiet,
        3,
      );
    target(name + " · " + value, 10, y, 580, 70, run);
  }
  function settings() {
    if (state.settingsPage) return connections(state.settingsPage);
    describe(
      "Settings",
      "Choose a wireless connection or change the display and distance units.",
    );
    for (const [i, kind] of Object.keys(wireless).entries()) {
      const radio = state[kind];
      const value = radio.pending
        ? "Connecting…"
        : (radio.connected ?? (radio.enabled ? "On" : "Off"));
      settingsRow(
        65 + i * 77,
        wireless[kind].title,
        value,
        () => (state.settingsPage = kind),
        kind,
      );
    }
    const rows = [
      ["Wallpaper", "daylight", "Dusk", "Day"],
      ["Distance", "imperial", "Metres", "Feet"],
      ["Key light", "led", "Off", "On"],
    ];
    rows.forEach(([name, key, off, on], i) => {
      settingsRow(
        219 + i * 77,
        name,
        state[key] ? on : off,
        () => (state[key] = !state[key]),
      );
    });
  }
  function connect(radio, name) {
    radio.pending = { name, at: seconds() + 1.2 };
    state.accessory = null;
  }
  function accessoryDetails(radio) {
    const name = state.accessory;
    const paired = radio.paired.has(name);
    const connected = radio.connected === name;
    label(name, 300, 166, 40, ice, "center");
    text(
      connected ? "Connected" : paired ? "Paired" : "Pair with this device?",
      300,
      222,
      26,
      quiet,
      "center",
    );
    const items = [["Cancel", () => (state.accessory = null)]];
    if (paired)
      items.push([
        "Forget",
        () => {
          if (connected) radio.connected = null;
          radio.paired.delete(name);
          state.accessory = null;
        },
      ]);
    if (connected)
      items.push([
        "Disconnect",
        () => {
          radio.connected = null;
          state.accessory = null;
        },
      ]);
    else items.push([paired ? "Connect" : "Pair", () => connect(radio, name)]);
    controls(items, items.length - 1);
  }
  function connections(kind) {
    const radio = state[kind],
      { title, items, color } = wireless[kind];
    const bt = kind === "bluetooth";
    describe(
      title,
      bt
        ? "Choose an accessory to pair, reconnect or forget it."
        : "Select a network to join it. Tap the connected network to disconnect.",
    );
    if (state.accessory) return accessoryDetails(radio);
    box(10, 66, 580, 78, "#1a2938", 14);
    wirelessIcon(kind, 51, 105, 0.95, color);
    label(title, 91, 116, 30);
    box(486, 84, 81, 42, radio.enabled ? color : "#455466", 21);
    box(
      radio.enabled ? 529 : 490,
      88,
      34,
      34,
      radio.enabled ? "#0d2032" : ice,
      17,
    );
    target(title + (radio.enabled ? " off" : " on"), 10, 66, 580, 78, () => {
      radio.enabled = !radio.enabled;
      radio.connected = radio.pending = null;
    });
    if (!radio.enabled) {
      label(title + " is off", 300, 265, 31, ice, "center");
      text(
        bt ? "Turn on to find accessories" : "Turn on to find networks",
        300,
        312,
        23,
        quiet,
        "center",
      );
      return;
    }
    text(bt ? "DEVICES" : "NETWORKS", 24, 181, 22, quiet);
    items.forEach((name, i) => {
      const pending = radio.pending?.name === name;
      const connected = radio.connected === name;
      let value;
      if (pending)
        value = bt && !radio.paired.has(name) ? "Pairing…" : "Connecting…";
      else if (connected) value = "Connected";
      else if (bt) value = radio.paired.has(name) ? "Paired" : "Pair";
      else value = name === "Visitor Wi-Fi" ? "Open" : "Saved";
      const y = 195 + i * 84;
      box(10, y, 580, 76, connected ? "#173435" : "#172232", 14);
      label(name, 32, y + 48, 28);
      label(
        value,
        559,
        y + 47,
        24,
        connected ? aqua : pending ? warm : color,
        "right",
      );
      target(name + " · " + value, 10, y, 580, 76, () => {
        if (pending) {
          radio.pending = null;
          return;
        }
        radio.pending = null;
        if (bt) state.accessory = name;
        else if (connected) radio.connected = null;
        else connect(radio, name);
      });
    });
  }
  function openApp(i) {
    selected = i;
    active = apps[i];
    sleeping = false;
    state.replying = false;
    settingsRoot();
    if (i === 0) state.unread = false;
  }
  function home() {
    active = null;
    sleeping = false;
  }
  function advanceSimulation(now) {
    for (const radio of [state.wifi, state.bluetooth]) {
      if (radio.pending && now >= radio.pending.at) {
        radio.connected = radio.pending.name;
        radio.paired?.add(radio.connected);
        radio.pending = null;
      }
    }
    if (state.incoming && now >= state.incoming.at) {
      state.chat.push(["ADA", state.incoming.body]);
      state.chat = state.chat.slice(-3);
      state.incoming = null;
      state.flashUntil = now + 0.8;
      state.unread = sleeping || active !== apps[0];
    }
    const memo = state.memo;
    if (memo.mode === "recording")
      memo.duration = Math.min(now - memo.start, 30);
    if (
      (memo.mode === "recording" && memo.duration >= 30) ||
      (memo.mode === "playing" && now - memo.start >= memo.duration)
    )
      memo.mode = "ready";
  }
  function draw() {
    const now = seconds();
    if (tourStart !== null) advanceTour(now);
    advanceSimulation(now);
    targets = [];
    adjust = null;
    demo.dataset.view = sleeping ? "sleep" : (active?.name ?? "home");
    demo.dataset.touring = String(tourStart !== null);
    power.title = sleeping ? "Wake" : "Sleep";
    power.setAttribute("aria-label", power.title);
    if (sleeping) {
      box(0, 0, 600, 450, "#000");
      light(apps[0]);
      describe("Sleeping", "Tap the screen or the top key to wake the device.");
      target("Wake screen", 0, 0, 600, 450, wake);
      adjust = wake;
    } else {
      if (active) {
        box(0, 0, 600, 450, "#070f19");
        light(active);
        active.app(now);
      } else launcher();
      statusBar();
    }
    if (state.flashUntil && !sleeping) {
      if (now < state.flashUntil) light(apps[0], 1.35);
      else state.flashUntil = 0;
    }
    syncTargets();
  }
  function move(step) {
    takeControl();
    if (adjust) return adjust(step);
    const items = Array.from(touch.children);
    const i = panelSelection ?? items.indexOf(document.activeElement);
    panelSelection =
      i < 0
        ? step > 0
          ? 0
          : items.length - 1
        : (i + step + items.length) % items.length;
    items[panelSelection].focus({ preventScroll: true });
  }
  function wake() {
    sleeping = false;
    if (active === apps[0]) state.unread = false;
  }
  function bind(node, run) {
    node.onclick = () => activate(run);
  }
  const stage = demo.querySelector(".stage");
  // Stop before a scene transition can replace a pressed target. The normal
  // click handler still runs, including for keyboard or assistive activation.
  stage.addEventListener("pointerdown", takeControl, true);
  stage.addEventListener("click", takeControl, true);
  bind(key, home);
  for (const [name, step] of [
    [".up", -1],
    [".down", 1],
  ]) {
    demo.querySelector(name).onclick = () => {
      move(step);
      draw();
    };
  }
  bind(power, () => {
    if (sleeping) wake();
    else {
      sleeping = true;
    }
  });
  bind(el("reset"), () => {
    sceneIndex = -1;
    tourStart = seconds();
  });
  demo.addEventListener("keydown", (event) => {
    if (event.altKey || event.metaKey || event.ctrlKey) return;
    const step = { ArrowUp: -1, ArrowLeft: -1, ArrowRight: 1, ArrowDown: 1 }[
      event.key
    ];
    if (event.key === "Escape") {
      panelSelection = null;
      home();
    } else if (step) move(step);
    else return;
    takeControl();
    event.preventDefault();
    draw();
    if (!active && !sleeping)
      touch.children[selected].focus({ preventScroll: true });
  });
  draw();
  document.fonts.ready.then(draw);
  setInterval(() => {
    if (document.hidden) return;
    if (
      (tourStart !== null && sceneAt(seconds()) !== sceneIndex) ||
      (state.wifi.pending && seconds() >= state.wifi.pending.at) ||
      (state.bluetooth.pending && seconds() >= state.bluetooth.pending.at) ||
      (state.incoming && seconds() >= state.incoming.at) ||
      (state.flashUntil && seconds() >= state.flashUntil && !sleeping) ||
      (!sleeping &&
        (active === apps[1] ||
          (active === apps[2] && state.freeze === null) ||
          (active === apps[4] && state.memo.mode !== "ready") ||
          active === apps[3]))
    )
      draw();
  }, 80);
})();
