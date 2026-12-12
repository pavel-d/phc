// Bake the simulator's first scene for offline GLB viewers.
const { createCanvas, GlobalFonts } = require("@napi-rs/canvas");
const { JSDOM } = require("jsdom");
const { readFileSync } = require("node:fs");
const dom = new JSDOM(readFileSync("site/index.html", "utf8"), {
  runScripts: "outside-only",
  pretendToBeVisual: true,
});
const w = dom.window;
const screen = createCanvas(600, 450);
GlobalFonts.registerFromPath("site/plex.woff2", "Plex");
w.HTMLCanvasElement.prototype.getContext = () => screen.getContext("2d");
let now = 0,
  redraw;
Object.defineProperty(w.performance, "now", { value: () => now });
w.document.fonts = { ready: Promise.resolve() };
w.setInterval = (fn) => {
  redraw = fn;
};
w.eval(readFileSync("site/sim.js", "utf8"));
now = 4100;
redraw();
process.stdout.write(screen.toBuffer("image/png"));
w.document.fonts.ready.then(() => w.close());
