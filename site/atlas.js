for (const [id, back] of [
  ["topMap", false],
  ["bottomMap", true],
]) {
  const target = document.getElementById(id);
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 2576 1768");
  svg.setAttribute("aria-hidden", "true");
  function element(type, attrs) {
    const el = document.createElementNS(svg.namespaceURI, type);
    for (const [key, value] of Object.entries(attrs))
      el.setAttribute(key, value);
    svg.append(el);
    return el;
  }
  const board = target.firstElementChild;
  const legend = new Map();
  const tooltip = document.createElement("div");
  tooltip.className = "part-name";
  tooltip.hidden = true;
  board.append(tooltip);
  const outline = element("rect", { class: "part-outline", rx: 9 });
  const bodies = new Map();
  let selected;
  function highlight(ref) {
    if (selected === ref) return;
    legend.get(selected)?.row.classList.remove("selected");
    legend.get(selected)?.tag.classList.remove("selected");
    selected = ref;
    const body = bodies.get(ref);
    board.classList.toggle("inspecting", !!body);
    tooltip.hidden = !body;
    if (!body) return;
    const { value, group, x, y, w, h } = body;
    const caption = legend.get(ref);
    caption?.row.classList.add("selected");
    caption?.tag.classList.add("selected");
    for (const [attr, n] of Object.entries({
      x: x - w / 2 - 7,
      y: y - h / 2 - 7,
      width: w + 14,
      height: h + 14,
    }))
      outline.setAttribute(attr, n);
    const title = document.createElement("strong");
    title.textContent = ref + " · " + (caption?.label || value);
    const info = document.createElement("span");
    info.textContent = caption ? value : group;
    tooltip.replaceChildren(title, info);
    const margin = tooltip.offsetWidth / 2 + 5;
    const top =
      ((y - h / 2) / 1768) * board.clientHeight - tooltip.offsetHeight - 12;
    tooltip.style.left =
      Math.max(
        margin,
        Math.min(board.clientWidth - margin, (x / 2576) * board.clientWidth),
      ) + "px";
    tooltip.style.top =
      (top >= 0 ? top : ((y + h / 2) / 1768) * board.clientHeight + 12) + "px";
  }
  function bind(node, ref) {
    node.addEventListener("pointerenter", () => highlight(ref));
    node.addEventListener("pointerleave", () => highlight());
  }
  for (const [ref, value, group, reverse, x, y, w, h] of window.phcBodies) {
    if (reverse !== back) continue;
    bodies.set(ref, { value, group, x, y, w, h });
    const part = element("rect", {
      "data-part": ref,
      x: x - w / 2,
      y: y - h / 2,
      width: w,
      height: h,
      fill: "transparent",
    });
    bind(part, ref);
  }
  window.phcLocations
    .filter((row) => row[2] === back)
    .forEach(([ref, label, , x, y, a, b], index) => {
      const tag = (index + 1).toString().padStart(2, "0");
      element("line", {
        x1: x,
        x2: a,
        y1: y,
        y2: b,
        stroke: "#031917",
        "stroke-width": 11,
      });
      element("line", {
        x1: x,
        x2: a,
        y1: y,
        y2: b,
        stroke: "#cdfde8",
        "stroke-width": 4,
      });
      element("circle", {
        cx: x,
        cy: y,
        r: 10,
        fill: "#ffce6d",
        stroke: "#050f0c",
        "stroke-width": 3,
      });
      const marker = element("circle", {
        "data-callout": ref,
        cx: a,
        cy: b,
        r: 42,
        fill: "#041310",
        stroke: "#88ffcf",
        "stroke-width": 5,
      });
      element("text", {
        x: a,
        y: b + 14,
        "font-size": 40,
        fill: "#d7ffee",
        "text-anchor": "middle",
        "font-family": "Plex,monospace",
      }).textContent = tag;
      const row = document.createElement("li");
      for (const txt of [tag, ref, label]) {
        const span = document.createElement("span");
        span.textContent = txt;
        row.append(span);
      }
      legend.set(ref, { label, row, tag: marker });
      row.tabIndex = 0;
      bind(row, ref);
      bind(marker, ref);
      row.addEventListener("focus", () => highlight(ref));
      row.addEventListener("blur", () => highlight());
      target.querySelector("ol").append(row);
    });
  board.append(svg);
  target.addEventListener("keydown", (event) => {
    if (event.key === "Escape") highlight();
  });
  window.addEventListener("resize", () => highlight());
  document.addEventListener("pointerdown", (event) => {
    if (!target.contains(event.target)) highlight();
  });
}
